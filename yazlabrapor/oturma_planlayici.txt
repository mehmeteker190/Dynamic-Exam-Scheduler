# -*- coding: utf-8 -*-
import psycopg2
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


# -------------------- Veritabanı bağlantısı --------------------
def get_db_connection():
    """PostgreSQL bağlantısı döndürür."""
    try:
        return psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432"
        )
    except Exception as e:
        print(" Veritabanı bağlantı hatası:", e)
        return None


# -------------------- Oturma Planlayıcı --------------------
class OturmaPlanlayici:
    def __init__(self, sinav_bilgisi, bolum_id=None):
        """
        sinav_bilgisi: (sinav_id, ders_adi, tarih, saat, derslik_adi)
        bolum_id: isteğe bağlı, eğer dışarıdan verilirse bu kullanılacak
        """
        if not sinav_bilgisi or len(sinav_bilgisi) < 5:
            raise ValueError("❌ Geçersiz sınav bilgisi gönderildi!")

        # 1️⃣ Temel alanlar
        try:
            self.sinav_id = int(sinav_bilgisi[0]) if sinav_bilgisi[0] not in (
                None, '', 'NULL') else None
        except Exception:
            self.sinav_id = None

        self.ders_adi = sinav_bilgisi[1]
        self.tarih = str(sinav_bilgisi[2])
        self.saat = str(sinav_bilgisi[3])
        self.ilk_derslik = sinav_bilgisi[4].strip()

        self.ogrenciler = []
        self.derslikler = []       # Artık birden fazla derslik destekleniyor
        self.koordinatlar = []

        # 2️⃣ Bölüm ID'yi öncelikle dışarıdan al
        if bolum_id is not None:
            self.bolum_id = bolum_id
        else:
            # 3️⃣ Dışarıdan verilmemişse sinav tablosundan otomatik bul
            try:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SET search_path TO bilgisayar;")
                cur.execute("""
                    SELECT d.bolum_id
                    FROM sinav s
                    JOIN ders d ON s.ders_id = d.ders_id
                    WHERE s.sinav_id = %s;
                """, (self.sinav_id,))
                row = cur.fetchone()
                conn.close()

                if row and row[0]:
                    self.bolum_id = int(row[0])
                else:
                    self.bolum_id = 1  # varsayılan olarak Bilgisayar Müh.
            except Exception as e:
                print(f"[HATA] Bölüm ID alınamadı: {e}")
                self.bolum_id = 1

        print(
            f"[DEBUG] OturmaPlanlayici başlatıldı -> sinav_id={self.sinav_id}, ders={self.ders_adi}, bolum_id={self.bolum_id}")
        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    def verileri_yukle(self):
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SET search_path TO bilgisayar;")

        # 1️⃣ Aynı derse ait tüm sınav_id'leri sırala
        cur.execute("""
            SELECT sinav_id 
            FROM sinav 
            WHERE ders_id = (SELECT ders_id FROM sinav WHERE sinav_id = %s)
            ORDER BY sinav_id;
        """, (self.sinav_id,))
        tum_sinavlar = [row[0] for row in cur.fetchall()]

        # 2️⃣ Tüm öğrencileri sırayla çek
        cur.execute("""
            SELECT o.ogrenci_id, o.ad_soyad
            FROM ogrenci o
            JOIN ogrenci_ders od ON o.ogrenci_id = od.ogrenci_id
            WHERE od.ders_id = (SELECT ders_id FROM sinav WHERE sinav_id = %s)
            ORDER BY o.ogrenci_id;
        """, (self.sinav_id,))
        tum_ogrenciler = cur.fetchall()

        toplam = len(tum_ogrenciler)
        sinav_sayisi = len(tum_sinavlar)
        if sinav_sayisi == 0:
            raise ValueError("Bu derse ait sınav kaydı yok.")

        # 3️⃣ Öğrencileri eşit (veya neredeyse eşit) böl
        bolum = toplam // sinav_sayisi
        kalan = toplam % sinav_sayisi

        # 4️⃣ Bu sınavın indexini bul
        idx = tum_sinavlar.index(self.sinav_id)
        basla = idx * bolum + min(idx, kalan)
        bitis = basla + bolum + (1 if idx < kalan else 0)

        self.ogrenciler = tum_ogrenciler[basla:bitis]
        print(
            f"[DEBUG] sinav_id={self.sinav_id} -> {len(self.ogrenciler)} öğrenci ({basla}-{bitis})")

        conn.close()

    # -------------------- Plan oluştur --------------------
    def olustur_oturma_plani(self):
        """
        Öğrencileri, tek sınav (sinav_id) için atanmış tüm dersliklere kapasiteye göre sırayla yerleştirir.
        Her öğrenci yalnızca bir derslikte yer alır.
        """
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SET search_path TO bilgisayar;")

        # --- Sınava kayıtlı öğrencileri al ---
        cur.execute("""
            SELECT o.ogrenci_id, o.ad_soyad
            FROM ogrenci o
            JOIN ogrenci_ders od ON o.ogrenci_id = od.ogrenci_id
            WHERE od.ders_id = (
                SELECT ders_id FROM sinav WHERE sinav_id = %s
            )
            ORDER BY o.ogrenci_id;
        """, (self.sinav_id,))
        self.ogrenciler = cur.fetchall()

        toplam_ogr = len(self.ogrenciler)
        ogr_index = 0
        print(f"Toplam öğrenci sayısı: {toplam_ogr}")

        # --- Bu sınava atanmış derslikleri getir ---
        cur.execute("""
            SELECT d.derslik_id, d.derslik_adi, d.sira_sayisi, d.sutun_sayisi,
                d.oturma_tipi, COALESCE(d.kapasite, 0)
            FROM sinav_derslik sd
            JOIN derslik d ON sd.derslik_id = d.derslik_id
            WHERE sd.sinav_id = %s
            ORDER BY d.kapasite DESC, d.derslik_id ASC;
        """, (self.sinav_id,))
        self.derslikler = cur.fetchall()

        if not self.derslikler:
            print(f"[UYARI] Bu sınav için sinav_derslik kaydı yok — işlem atlandı.")
            conn.close()
            return

        # --- Her dersliği sırayla doldur ---
        for derslik_id, derslik_adi, sira_sayisi, sutun_sayisi, oturma_tipi, kapasite in self.derslikler:
            if ogr_index >= toplam_ogr:
                break

            # 🔹 Koltuk tipi belirle (sadece 2’li ve 3’lü)
            oturma_tipi_str = str(oturma_tipi or "").strip()
            if oturma_tipi_str.startswith("3"):
                koltuk_per_desk = 3
                seat_indices = [0, 2]  # orta boş
            else:
                koltuk_per_desk = 2
                seat_indices = [0]     # sağ boş

            # 🔹 Kapasite null veya 0 ise otomatik hesapla
            if not kapasite or kapasite <= 0:
                kapasite = sira_sayisi * sutun_sayisi * len(seat_indices)

            # 🔹 Bu sınıfa atanacak öğrenci sayısı
            kalan = toplam_ogr - ogr_index
            derslik_kapasite = min(kapasite, kalan)
            derslik_ogrenciler = self.ogrenciler[ogr_index: ogr_index +
                                                 derslik_kapasite]
            ogr_index += derslik_kapasite

            print(
                f"{derslik_adi} ({oturma_tipi}) sınıfına {len(derslik_ogrenciler)} öğrenci atanıyor.")

            # --- Koltuklara yerleştir ---
            idx = 0
            for sira in range(1, sira_sayisi + 1):
                for sutun in range(1, sutun_sayisi + 1):
                    for seat_index in seat_indices:
                        if idx >= len(derslik_ogrenciler):
                            break
                        ogr_id, ad_soyad = derslik_ogrenciler[idx]
                        idx += 1

                        cur.execute("""
                            INSERT INTO oturma_plani (sinav_id, ogrenci_id, derslik_adi, sira, sutun, seat_idx)
                            VALUES (%s, %s, %s, %s, %s, %s);
                        """, (self.sinav_id, ogr_id, derslik_adi, sira, sutun, seat_index))

                    if idx >= len(derslik_ogrenciler):
                        break
                if idx >= len(derslik_ogrenciler):
                    break

        conn.commit()
        cur.close()
        conn.close()
        print(
            f"Oturma planı tamamlandı. {ogr_index}/{toplam_ogr} öğrenci yerleştirildi.")

    # -------------------- Veritabanına yaz --------------------
    def kaydet_veritabani(self):
        print(
            f"[DEBUG] kaydet_veritabani çağrıldı -> sinav_id={self.sinav_id}")
        if not self.sinav_id:
            print(" sinav_id boş! Kayıt yapılmadı.")
            return
        if not self.koordinatlar:
            print(" Kayıt edilecek öğrenci listesi boş.")
            return

        conn = get_db_connection()
        if not conn:
            print(" Veritabanına bağlanılamadı.")
            return

        cur = conn.cursor()
        cur.execute("SET search_path TO bilgisayar;")

        # Eski kayıtları sil
        cur.execute("DELETE FROM oturma_plani WHERE sinav_id = %s;",
                    (self.sinav_id,))

        # Yeni kayıtları ekle
        for ogr_id, _, derslik_adi, sira, sutun in self.koordinatlar:
            cur.execute("""
                INSERT INTO oturma_plani (sinav_id, ogrenci_id, derslik_adi, sira, sutun)
                VALUES (%s, %s, %s, %s, %s);
            """, (self.sinav_id, ogr_id, derslik_adi.strip(), sira, sutun))

        conn.commit()
        conn.close()
        print(
            f"[OK] {len(self.koordinatlar)} kayıt sinav_id={self.sinav_id} için kaydedildi.")

    # -------------------- PDF oluştur --------------------
    def pdf_olustur(self, dosya_adi="oturma_plani.pdf"):
        if not self.koordinatlar:
            print(" PDF oluşturulamadı: oturma planı yok.")
            return

        c = canvas.Canvas(dosya_adi, pagesize=A4)
        c.setTitle(f"Oturma Planı - {self.ders_adi}")

        x0, y0 = 50, 750
        masa_gen, masa_yuk, bosluk = 40, 25, 10

        for ogr_id, ad_soyad, derslik_adi, satir, sutun in self.koordinatlar:
            x = x0 + (sutun - 1) * (masa_gen + bosluk)
            y = y0 - (satir - 1) * (masa_yuk + bosluk)
            c.rect(x, y, masa_gen, masa_yuk)
            c.setFont("Helvetica", 6)
            c.drawString(x + 3, y + 8, str(ogr_id))

        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, 820, f"{self.ders_adi} - {self.tarih} {self.saat}")
        c.save()
        print(f"[OK] PDF oluşturuldu: {dosya_adi}")
