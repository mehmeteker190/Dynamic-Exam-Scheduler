# -*- coding: utf-8 -*-
import random
from collections import defaultdict
from PySide6.QtCore import QDate, QTime
import psycopg2
import sys
from collections import defaultdict
from collections import defaultdict, OrderedDict


sys.stdout.reconfigure(encoding='utf-8')


# ------------------ Veritabanı bağlantısı ------------------
def get_db_connection():
    """PostgreSQL bağlantısı oluşturur"""
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432"
    )


# ------------------ Ana Planlayıcı ------------------


class SinavPlanlayici:
    def __init__(self, kisitlar):
        self.kisitlar = kisitlar
        self.dersler = []
        self.derslikler = []
        self.ogrenci_ders = defaultdict(list)
        self.ders_to_ogr = defaultdict(list)
        self.plan = []
        self.hatalar = []

        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------ 1️⃣ Veritabanı Verilerini Yükle ------------------

    def yukle_veriler(self):
        conn = None
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # --- Dersler ---
            placeholders = ",".join(["%s"] * len(self.kisitlar["dersler"]))
            cur.execute(f"""
                SELECT ders_id, ders_adi, sinif, bolum_id
                FROM ders
                WHERE ders_adi IN ({placeholders});
            """, tuple(self.kisitlar["dersler"]))
            self.dersler = cur.fetchall()

            # --- Derslikler ---
            cur.execute("""
                SELECT derslik_id, derslik_adi, kapasite, bolum_id
                FROM derslik
                ORDER BY kapasite DESC;
            """)
            self.derslikler = cur.fetchall()

            # --- Öğrenci - Ders ilişkileri ---
            cur.execute("SELECT ogrenci_id, ders_id FROM ogrenci_ders;")
            self.ogrenci_ders.clear()
            for ogr_id, ders_id in cur.fetchall():
                self.ogrenci_ders[ogr_id].append(ders_id)

            # --- Ters indeks: ders -> öğrenciler ---
            self.ders_to_ogr.clear()
            for ogr, ders_list in self.ogrenci_ders.items():
                for d in ders_list:
                    self.ders_to_ogr[d].append(ogr)

        except Exception as e:
            self.hatalar.append(f"[HATA] Veritabanı okuma hatası: {e}")
        finally:
            if conn:
                conn.close()

    # ------------------ 2️⃣ Sınav Planlama Motoru ------------------
    def planla(self):
        print("[TRACE] planla() başladı")
        self.plan.clear()
        self.hatalar.clear()
        self.yukle_veriler()
        islenmis_dersler = set()

        if not self.dersler or not self.derslikler:
            self.hatalar.append("[HATA] Ders veya derslik verisi bulunamadı.")
            return

        # --- Kısıtlar ---
        bas = QDate.fromString(self.kisitlar["baslangic"], "yyyy-MM-dd")
        bit = QDate.fromString(self.kisitlar["bitis"], "yyyy-MM-dd")
        kapali = set(self.kisitlar.get("kapali_gunler", []))
        sure = int(self.kisitlar.get("sure", 75))
        bekleme = int(self.kisitlar.get("bekleme", 15))

        # --- Tarih aralığı içinde sınav yapılabilir günleri oluştur ---
        gunler = []
        t = bas

        # Türkçe ve İngilizce gün adları eşleştiriliyor
        gun_map = {
            "monday": "Pazartesi",
            "tuesday": "Salı",
            "wednesday": "Çarşamba",
            "thursday": "Perşembe",
            "friday": "Cuma",
            "saturday": "Cumartesi",
            "sunday": "Pazar"
        }

        # Kullanıcının seçtiği kapalı günleri normalize et
        kapali_gunler = set(g.lower()
                            for g in self.kisitlar.get("kapali_gunler", []))

        while t <= bit:
            gun_adi_en = t.toString("dddd").lower()
            gun_adi_tr = gun_map.get(gun_adi_en, gun_adi_en).lower()
            if gun_adi_tr not in kapali_gunler:
                gunler.append(t)
            else:
                print(
                    f"[SKIP] {gun_adi_tr.capitalize()} ({t.toString('yyyy-MM-dd')}) sınav yapılmayacak.")
            t = t.addDays(1)

        if not gunler:
            self.hatalar.append(
                "[HATA] Seçilen tarih aralığında sınav yapılabilecek gün yok!")
            return

        # --- Slotlar (10:00 - 19:00) ---
        bas_saati, bit_saati = 10, 19
        slotlar = []
        dakika = bas_saati * 60
        while dakika + sure <= bit_saati * 60:
            h, m = divmod(dakika, 60)
            slotlar.append(QTime(h, m))
            dakika += (sure + bekleme)

        if not slotlar:
            self.hatalar.append(
                "[HATA] Geçerli saat aralığında slot bulunamadı!")
            return

        # --- Planlama döngüsü ---
        sinif_dersleri = defaultdict(list)
        for ders_id, ad, sinif, bolum_id in self.dersler:
            sinif_dersleri[sinif].append((ders_id, ad, bolum_id))

        dolu_derslikler = set()
        ogr_takvim = defaultdict(list)
        def tm_str(qd): return qd.toString("yyyy-MM-dd")
        def tt_str(qt): return qt.toString("HH:mm")

        for sinif, ders_list in sinif_dersleri.items():
            random.shuffle(ders_list)
            for ders_id, ders_adi, bolum_id in ders_list:

                if ders_id in islenmis_dersler:
                    continue

                ogrenciler = self.ders_to_ogr.get(ders_id, [])
                if not ogrenciler:
                    continue

                adaylar = [(g, s) for g in gunler for s in slotlar]
                random.shuffle(adaylar)
                yerlesti = False

                for g, s in adaylar:
                    gstr, sstr = tm_str(g), tt_str(s)

                    # Öğrenci çakışma kontrolü
                    uygun_ogrenciler = []
                    for ogr in ogrenciler:
                        if not any(
                            gt == gstr and abs(
                                (s.hour() * 60 + s.minute()) -
                                (int(st[:2]) * 60 + int(st[3:]))
                            ) < bekleme
                            for gt, st in ogr_takvim[ogr]
                        ):
                            uygun_ogrenciler.append(ogr)
                    if not uygun_ogrenciler:
                        continue

                    # Derslik kapasite kontrolü
                    kalan = len(uygun_ogrenciler)
                    secilen = []
                    for derslik_id, derslik_adi, kapasite, bolumX in self.derslikler:
                        if bolumX != bolum_id:
                            continue
                        if (gstr, sstr, derslik_id) in dolu_derslikler:
                            continue
                        secilen.append((derslik_id, derslik_adi))
                        dolu_derslikler.add((gstr, sstr, derslik_id))
                        kalan -= kapasite
                        if kalan <= 0:
                            break
                    if kalan > 0:
                        continue

                    # Yerleşim başarılı
                    for ogr in uygun_ogrenciler:
                        ogr_takvim[ogr].append((gstr, sstr))

                    for _, d_adi in secilen:
                        kayit = (gstr, sstr, ders_adi, d_adi)
                        if kayit not in self.plan:
                            self.plan.append(kayit)

                    islenmis_dersler.add(ders_id)
                    yerlesti = True
                    break

                if not yerlesti:
                    self.hatalar.append(
                        f"[UYARI] '{ders_adi}' dersi için uygun zaman veya derslik bulunamadı.")

        # --- Veritabanına kaydet ---
        self.plan.sort(key=lambda x: (x[0], x[1]))

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # Eski kayıtları temizle
            cur.execute("DELETE FROM sinav_derslik;")
            cur.execute("DELETE FROM sinav;")
            cur.execute("DELETE FROM oturma_plani;")
            conn.commit()
            print("[OK] Eski sınav ve derslik kayıtları temizlendi.")

            # 1) self.plan -> aynı (tarih,saat,ders) için bir sınav, birden çok derslik
            # self.plan elemanı: (gstr, sstr, ders_adi, derslik_adi)
            # key: (gstr, sstr, ders_adi) -> [derslik_adi,...]
            exam_groups = defaultdict(list)

            for gstr, sstr, ders_adi, derslik_adi in self.plan:
                exam_groups[(gstr, sstr, ders_adi)].append(derslik_adi)

            # 2) Her benzersiz sınav için SINAV kaydını bir kez oluştur, tüm derslikleri sinav_derslik'e yaz
            for (gstr, sstr, ders_adi), derslik_adlari in exam_groups.items():
                # ders_id çek
                cur.execute(
                    "SELECT ders_id, bolum_id FROM ders WHERE ders_adi = %s;", (ders_adi,))
                row = cur.fetchone()
                if not row:
                    print(f"[UYARI] Ders bulunamadı: {ders_adi}")
                    continue
                ders_id, bolum_id = row

                # Bu sınava bağlanacak derslik_id listesini sırayla hazırla (tekrarı engelle)
                unique_derslik_adlari = list(
                    OrderedDict.fromkeys(derslik_adlari))
                derslik_id_list = []
                for d_adi in unique_derslik_adlari:
                    cur.execute(
                        "SELECT derslik_id FROM derslik WHERE derslik_adi = %s;", (d_adi,))
                    dr = cur.fetchone()
                    if dr:
                        derslik_id_list.append((dr[0], d_adi))
                    else:
                        print(f"[UYARI] Derslik bulunamadı: {d_adi}")

                if not derslik_id_list:
                    print(
                        f"[UYARI] '{ders_adi}' için derslik listesi boş, sınav eklenmedi.")
                    continue

                # Eğer sinav.derslik_id NOT NULL ise birincil dersliği sinav tablosuna yaz,
                # yoksa NULL yazmak istiyorsan bu satırı uyarlayabilirsin.
                primary_derslik_id = derslik_id_list[0][0]

                # Aynı ders + tarih + saat varsa tekrar oluşturma (idempotent)
                cur.execute("""
                    SELECT sinav_id FROM sinav
                    WHERE ders_id = %s AND tarih = %s AND saat = %s
                    LIMIT 1;
                """, (ders_id, gstr, sstr))
                exist = cur.fetchone()

                if exist:
                    sinav_id = exist[0]
                    print(
                        f"[INFO] Var olan sınav bulundu: sinav_id={sinav_id} ({ders_adi} {gstr} {sstr})")
                else:
                    cur.execute("""
                        INSERT INTO sinav (ders_id, derslik_id, tarih, saat)
                        VALUES (%s, %s, %s, %s)
                        RETURNING sinav_id;
                    """, (ders_id, primary_derslik_id, gstr, sstr))
                    sinav_id = cur.fetchone()[0]
                    print(
                        f"[ATAMA] sinav_id={sinav_id} oluşturuldu: {ders_adi} {gstr} {sstr}")

                # Tüm derslikleri sinav_derslik’e yaz (tekrarları önle)
                for derslik_id, d_adi in derslik_id_list:
                    cur.execute("""
                        INSERT INTO sinav_derslik (sinav_id, derslik_id)
                        VALUES (%s, %s)
                        ON CONFLICT DO NOTHING;
                    """, (sinav_id, derslik_id))
                    print(
                        f"[ATAMA] sinav_id={sinav_id} için derslik eklendi: {d_adi}")

            conn.commit()
            conn.close()
            print("[OK] Sınav planı başarıyla kaydedildi.")

        except Exception as e:
            print("[HATA] planla() sırasında hata:", e)

    # ------------------ 3️⃣ Planı Döndür ------------------
    def get_plan(self):
        return self.plan, self.hatalar
