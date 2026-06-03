# -*- coding: utf-8 -*-
import psycopg2
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QDialog,
    QGraphicsScene, QGraphicsView, QComboBox
)
from PySide6.QtGui import QFont, QIcon, QColor
from PySide6.QtCore import Qt
from derslik_penceresi import DerslikPenceresi, get_db_connection
from collections import defaultdict
from PySide6.QtWidgets import QGraphicsView, QCheckBox, QVBoxLayout, QDialog, QMessageBox
from PySide6.QtGui import QPainter, QKeySequence, QShortcut

# oturma_plani_penceresi.py'nin en üstüne ekle
global_scene_dict = {}
# ogrenci_bilgileri_ekle(scene, sinav_id) çağrısından sonra:

# ------------------ VERİTABANI BAĞLANTISI ------------------


def get_db_connection():
    """PostgreSQL veritabanı bağlantısı kurar."""
    try:
        conn = psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432"
        )
        print("Veritabanı bağlantısı başarılı.")
        return conn
    except Exception as e:
        print(f"Veritabanı bağlantı hatası: {e}")
        return None


# SCHEMA'nın tanımlı olduğundan emin olmalıyız
SCHEMA = "bilgisayar"  # Bu satırı kodda tanımlıyoruz


def get_bolum_adi(conn, bolum_id: int) -> str:
    """Bölüm adını döndürür."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT bolum_adi FROM {SCHEMA}.bolum WHERE bolum_id=%s;", (bolum_id,))
            row = cur.fetchone()
            if row:
                return row[0]
            else:
                return f"#{bolum_id}"
    except Exception as e:
        print(f"Veritabanı hatası: {e}")
        return f"#{bolum_id}"


# ------------------ OTURMA PLANI PENCERESİ ------------------

class OturmaPlaniPenceresi(QWidget):
    """Sınav listesi ve oturma düzeni görüntüleme arayüzü."""

    def __init__(self, bolum_id):
        super().__init__()
        self.bolum_id = bolum_id

        # Veritabanı bağlantısı
        conn = get_db_connection()

        if conn:
            # Bölüm adını almak için fonksiyonu çağırıyoruz
            self.bolum_adi = get_bolum_adi(conn, self.bolum_id)
        else:
            self.bolum_adi = f"#{self.bolum_id}"

        # DerslikPenceresi'ni başlatıyoruz, bolum_id'yi burada parametre olarak geçiriyoruz
        self.derslik_penceresi = DerslikPenceresi(bolum_id=self.bolum_id)

        # Pencere başlığını güncelliyoruz
        self.setWindowTitle(f"🪑 {self.bolum_adi} Oturma Planı")
        self.setWindowIcon(QIcon("icons/seat.png"))
        self.setGeometry(400, 200, 950, 600)

        # Ana layout
        ana_layout = QVBoxLayout()

        lbl_title = QLabel(f"{self.bolum_adi} - 📋 Tüm Sınavlar ve Derslikler")
        lbl_title.setFont(QFont("Arial", 16, QFont.Bold))
        lbl_title.setAlignment(Qt.AlignCenter)
        ana_layout.addWidget(lbl_title)

        # Tablo
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            ["Sınav Adı", "Tarih", "Saat", "Derslik(ler)"]
        )
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        ana_layout.addWidget(self.table)

        # Yenile butonu
        self.btn_yenile = QPushButton("🔄 Listeyi Yenile")
        self.btn_yenile.clicked.connect(self.verileri_yukle)
        ana_layout.addWidget(self.btn_yenile)

        self.btn_toplu = QPushButton(
            "🪑 Tüm Sınavlar İçin Oturma Planı Oluştur")
        self.btn_toplu.clicked.connect(self.tum_oturma_planlarini_olustur)
        ana_layout.addWidget(self.btn_toplu)

        self.btn_pdf_main = QPushButton("📄 Oturma Planı PDF Oluştur")
        self.btn_pdf_main.clicked.connect(self.pdf_secim_penceresi)
        ana_layout.addWidget(self.btn_pdf_main)

        self.setLayout(ana_layout)

        # İlk veri yükleme
        self.verileri_yukle()

        # Tabloya çift tıklayınca oturma düzeni aç
        self.table.itemDoubleClicked.connect(self.oturma_duzeni_goster)

        print(">> DerslikPenceresi tipi:", type(self.derslik_penceresi))

        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    def verileri_yukle(self):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 🔹 Dinamik sorgu: her zaman güncel sinav ve derslik ilişkilerini çeker
            cur.execute("""
                SELECT 
                    s.sinav_id,
                    d.ders_adi,
                    s.tarih,
                    s.saat,
                    COALESCE(
                        STRING_AGG(DISTINCT dl.derslik_adi, ', ' ORDER BY dl.derslik_adi),
                        '(derslik atanmamış)'
                    ) AS derslikler
                FROM bilgisayar.sinav s
                JOIN bilgisayar.ders d ON s.ders_id = d.ders_id
                LEFT JOIN bilgisayar.sinav_derslik sd ON s.sinav_id = sd.sinav_id
                LEFT JOIN bilgisayar.derslik dl ON sd.derslik_id = dl.derslik_id
                WHERE d.bolum_id = %s
                GROUP BY s.sinav_id, d.ders_adi, s.tarih, s.saat
                ORDER BY s.tarih, s.saat;
            """, (self.bolum_id,))

            veriler = cur.fetchall()
            conn.close()

            self.table.clearContents()
            self.table.setRowCount(len(veriler))

            for r, (sinav_id, ders_adi, tarih, saat, derslik_adi) in enumerate(veriler):
                # 0: Sınav Adı
                c0 = QTableWidgetItem(str(ders_adi))
                # 🔴 sinav_id’yi görünmez taşıyıcı olarak UserRole’a yaz
                c0.setData(Qt.UserRole, int(sinav_id))
                self.table.setItem(r, 0, c0)

                # 1: Tarih
                self.table.setItem(r, 1, QTableWidgetItem(str(tarih)))
                # 2: Saat
                self.table.setItem(r, 2, QTableWidgetItem(str(saat)))
                # 3: Derslik(ler)
                self.table.setItem(r, 3, QTableWidgetItem(str(derslik_adi)))
            print(f"[YENİLE] {len(veriler)} sınav listesi güncellendi.")

        except Exception as e:
            print(f"[HATA] Liste yenilemede hata: {e}")

    def oturma_duzeni_goster(self, derslik_adi):
        """Sınav seçildiğinde oturma düzenini (isimlerle birlikte) tek pencerede gösterir."""
        r = self.table.currentRow()

        if r < 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen bir sınav seçin.")
            return

        # 🔍 Debug: Tüm sütunlardaki metinleri sırayla yazdıralım
        col_sayisi = self.table.columnCount()
        print(f"[DEBUG] Seçilen satır: {r}, sütun sayısı: {col_sayisi}")
        for c in range(col_sayisi):
            hucre = self.table.item(r, c)
            print(f"  → [{c}] {hucre.text() if hucre else None}")

        # Tablo üzerinden doğru hücreden derslik adını al
        # 4: "Derslik" sütunu (gerekirse değiştir)
        derslik_item = self.table.item(r, 3)
        derslik_adi = derslik_item.text() if derslik_item else "-"

        sinav_id = self.table.item(r, 0).data(Qt.UserRole)
        ders_adi = self.table.item(r, 0).text()
        if sinav_id is None:
            QMessageBox.warning(
                self, "Hata", "Bu sınav için geçerli bir ID bulunamadı.")
            return

        try:
            # 1️⃣ sinav_id → derslik_id artık sinav_derslik’ten alınır
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute("""
                SELECT d.derslik_id
                FROM sinav_derslik sd
                JOIN derslik d ON sd.derslik_id = d.derslik_id
                WHERE sd.sinav_id = %s;
            """, (sinav_id,))
            row = cur.fetchone()
            conn.close()

            if not row or row[0] is None:
                QMessageBox.warning(
                    self, "Uyarı", "Bu sınav için derslik bulunamadı.")
                return

            derslik_id = int(row[0])

            # 2️⃣ Yeni sahne oluştur ve sınıf düzenini çiz
            scene = QGraphicsScene()

            print(f"[DEBUG] Scene kaydedildi: {derslik_adi}")
            global_scene_dict[derslik_adi] = scene

            print(f"[DEBUG] Toplam sahne sayısı: {len(global_scene_dict)}")

            self.derslik_penceresi.oturma_duzeni_ciz(derslik_id, scene)

            # 3️⃣ Aynı sahneye öğrencileri yerleştir
            self.ogrenci_bilgileri_ekle(scene, sinav_id, derslik_adi)

            # 4️⃣ Tek pencere oluştur
            dialog = QDialog(self)
            dialog.setWindowTitle(f"🪑 {ders_adi} - Oturma Düzeni")

            # ESC ve F11 kısayolları
            QShortcut(QKeySequence("Escape"), dialog, activated=dialog.close)

            def toggle_full():
                if dialog.isFullScreen():
                    dialog.showNormal()
                    dialog.resize(1900, 1030)
                    dialog.move(10, 10)
                else:
                    dialog.showFullScreen()

            QShortcut(QKeySequence("F11"), dialog, activated=toggle_full)

            # Görünüm (View)
            scene.setSceneRect(scene.itemsBoundingRect())
            view = QGraphicsView(scene)
            view.setStyleSheet("background-color: #f4f4f4;")
            view.setRenderHint(QPainter.Antialiasing, True)
            view.setResizeAnchor(QGraphicsView.AnchorViewCenter)
            view.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

            # Layout
            vbox = QVBoxLayout(dialog)
            vbox.addWidget(view)

            dialog.showNormal()
            dialog.resize(1900, 1030)
            dialog.move(10, 10)
            dialog.exec()

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(
                self, "Hata", f"Oturma düzeni görüntülenemedi:\n{e}")

    def ogrenci_bilgileri_ekle(self, scene, sinav_id, derslik_adi):
        """
        Oturma düzenine öğrenci isimlerini seat_map'e göre sahneye ekler.
        - 3’lü sıralarda orta koltuk (seat_idx=1) boş bırakılır.
        - 2’li sıralarda sağ koltuk (seat_idx=1) boş bırakılır.
        - Her öğrenci sadece 1 kez yazılır.
        """
        try:
            # derslik_adi bir QLabel/QTableWidgetItem olabilir; stringe indir
            if hasattr(derslik_adi, "text"):
                derslik_adi = str(derslik_adi.text())
            else:
                derslik_adi = str(derslik_adi)
            derslik_adi = derslik_adi.strip()

            print(
                f"[DEBUG] ogrenci_bilgileri_ekle -> sinav_id={sinav_id}, derslik_adi='{derslik_adi}'")

            # 0) seat_map kontrolü (önce sınıf çizilmiş olmalı)
            seat_map = getattr(self.derslik_penceresi, "seat_map", {})
            if not seat_map:
                print("[UYARI] seat_map boş; önce oturma düzeni çizilmelidir.")
                return

            # 1) DB bağlantısı
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 2) Bu SINAV ve BU DERSLİK için oturma planını çek
            #    Parametreyle gelen derslik_adi KULLANILIYOR (artık ezmiyoruz!)
            cur.execute("""
                SELECT o.ogrenci_no, o.ad_soyad, op.sira, op.sutun
                FROM oturma_plani op
                JOIN ogrenci o ON o.ogrenci_id = op.ogrenci_id
                WHERE op.sinav_id = %s
                AND op.derslik_adi = %s
                ORDER BY op.sira, op.sutun, o.ad_soyad;
            """, (sinav_id, derslik_adi))
            rows = cur.fetchall()
            conn.close()

            if not rows:
                print(f"[DEBUG] Bu sınav/derslik için oturma planı bulunamadı.")
                return

            print(f"[DEBUG] {len(rows)} kayıt çekildi.")

            # 3) Koltuk tipi -> aktif seat indexleri
            koltuk_per_desk = getattr(
                self.derslik_penceresi, "koltuk_per_desk", 2)
            aktif_indices = [0, 2] if int(koltuk_per_desk) == 3 else [0]

            # 4) (sıra,sütun) bazında grupla
            from collections import defaultdict
            buckets = defaultdict(list)
            for ogr_no, ad_soyad, sira, sutun in rows:
                if ad_soyad:
                    buckets[(int(sira), int(sutun))].append(
                        (str(ogr_no).strip(), str(ad_soyad).strip()))

            # 5) Aynı öğrenciyi ikinci kez yazma
            yazilan_ogrenciler = set()
            placed = 0

            # 6) İsimleri yerleştir
            for (sira, sutun), kisi_list in buckets.items():
                # Bu sıradaki aktif koltuk sayısı kadar koy
                for n, (ogr_no, ad_soyad) in enumerate(kisi_list):
                    if n >= len(aktif_indices):
                        break
                    if ogr_no in yazilan_ogrenciler:
                        continue
                    yazilan_ogrenciler.add(ogr_no)

                    seat_idx = aktif_indices[n]
                    key = (sira, sutun, seat_idx)
                    if key not in seat_map:
                        # Koltuk anahtarı yoksa atla
                        continue

                    x, y, w, h = seat_map[key]

                    # İsim
                    name_item = scene.addText(
                        ad_soyad, QFont("Arial", 12, QFont.Bold))
                    name_item.setDefaultTextColor(QColor(255, 0, 0))
                    name_w = name_item.boundingRect().width()
                    name_item.setPos(x + (w - name_w) / 2, y + (h - 20) / 2)

                    # ID
                    id_item = scene.addText(
                        f" {ogr_no}", QFont("Arial", 10))
                    id_item.setDefaultTextColor(QColor(255, 0, 0))
                    id_w = id_item.boundingRect().width()
                    id_item.setPos(x + (w - id_w) / 2, y + (h + 5) / 2)

                    placed += 1

            scene.update()
            print(
                f"[OK] {placed} öğrenci yerleştirildi (derslik='{derslik_adi}', sinav_id={sinav_id}).")

        except Exception as e:
            print(f"[HATA] Öğrenci bilgileri eklenemedi: {e}")
            QMessageBox.critical(
                self, "Hata", f"Öğrenci bilgileri eklenemedi:\n{e}")

    def tum_oturma_planlarini_olustur(self):
        """
        Tüm dersler için:
        - Dersi alan TÜM öğrencileri tek listede topla
        - O derse ait TÜM sınav_id + derslikleri (kapasite büyükten küçüğe) sırayla tara
        - Her derslikte yalnızca 'atanmamış' öğrencilerden kapasite kadar yerleştir
        - Aynı öğrenci ikinci kez hiçbir sınıfa yazılmaz
        """
        from collections import defaultdict
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 1) Tüm dersleri (en az bir sınavı olan) alalım
            cur.execute("""
                SELECT DISTINCT d.ders_id, d.ders_adi, d.bolum_id
                FROM sinav s
                JOIN ders d ON d.ders_id = s.ders_id
                ORDER BY d.ders_id;
            """)
            dersler = cur.fetchall()
            if not dersler:
                QMessageBox.warning(
                    self, "Uyarı", "Veritabanında sınav kaydı bulunamadı.")
                return

            toplam_islenen_ders = 0
            toplam_atanan_ogr = 0

            for ders_id, ders_adi, bolum_id in dersler:
                print(f"\n[DER S] {ders_adi} (ders_id={ders_id}) işleniyor...")

                # 2) Bu dersi alan TÜM öğrencileri (tek liste) al
                cur.execute("""
                    SELECT o.ogrenci_id, o.ad_soyad
                    FROM ogrenci o
                    JOIN ogrenci_ders od ON od.ogrenci_id = o.ogrenci_id
                    WHERE od.ders_id = %s
                    ORDER BY o.ogrenci_id;
                """, (ders_id,))
                tum_ogrenciler = cur.fetchall()
                if not tum_ogrenciler:
                    print(
                        f"[UYARI] {ders_adi} için öğrenci bulunamadı, atlanıyor.")
                    continue

                # 3) Bu derse ait TÜM sınav_id + derslikleri topla (kapasiteye göre sırala)
                #    Not: sinav tablosunda her satır zaten bir derslik ile ilişkili
                cur.execute("""
                    SELECT 
                        s.sinav_id,
                        dl.derslik_id,
                        dl.derslik_adi,
                        dl.sira_sayisi,
                        dl.sutun_sayisi,
                        dl.oturma_tipi,
                        COALESCE(dl.kapasite, 0) AS kapasite
                    FROM sinav s
                    JOIN sinav_derslik sd ON sd.sinav_id = s.sinav_id
                    JOIN derslik dl ON dl.derslik_id = sd.derslik_id
                    WHERE s.ders_id = %s
                    ORDER BY
                        CASE WHEN dl.kapasite IS NULL OR dl.kapasite = 0 THEN 0 ELSE dl.kapasite END DESC,
                        dl.derslik_adi ASC;
                """, (ders_id,))

                sinav_derslikleri = cur.fetchall()
                if not sinav_derslikleri:
                    print(
                        f"[UYARI] {ders_adi} için derslik/sınav bulunamadı, atlanıyor.")
                    continue

                # 3a) Kapasitesi 0/NULL olanlar için hesap (2'li -> [0], 3'lü -> [0,2])
                def hesapla_kapasite(sira, sutun, oturma_tipi_text):
                    if not sira or not sutun:
                        return 0
                    ot = str(oturma_tipi_text or "").strip()
                    koltuk_per_desk = 3 if ot.startswith("3") else 2
                    seat_indices = [0, 2] if koltuk_per_desk == 3 else [0]
                    return sira * sutun * len(seat_indices)

                # 4) Bu ders için mevcut oturma planlarını temizle (aynı dersin tüm sınavları)
                cur.execute("""
                    DELETE FROM oturma_plani
                    WHERE sinav_id IN (SELECT sinav_id FROM sinav WHERE ders_id = %s);
                """, (ders_id,))
                print(f"[TEMİZLE] {ders_adi} için eski oturma planı silindi.")

                # 5) Yerleştirme: öğrenciler tek kümeden sırayla, derslikler kapasite sırasıyla
                atanmis = set()  # ogrenci_id kümesi
                ogr_index = 0    # hızlı sıralı atama için ilave sayaç

                # Koltuk koordinatlarını üretici
                def seat_generator(sira_sayisi, sutun_sayisi, oturma_tipi_text):
                    ot = str(oturma_tipi_text or "").strip()
                    koltuk_per_desk = 3 if ot.startswith("3") else 2
                    seat_indices = [0, 2] if koltuk_per_desk == 3 else [0]
                    # Not: şemada seat_idx tutulmuyor; sira/sutun kolonlarına yazıyoruz.
                    # Eğer ileri de seat_idx eklenirse burada genişletilebilir.
                    for sira in range(1, (sira_sayisi or 0) + 1):
                        for sutun in range(1, (sutun_sayisi or 0) + 1):
                            for _ in seat_indices:
                                yield (sira, sutun)

                for (sinav_id, derslik_id, derslik_adi, sira_say, sutun_say, otur_tip, kap) in sinav_derslikleri:
                    # Kapasiteyi netleştir
                    kapasite = kap if kap and kap > 0 else hesapla_kapasite(
                        sira_say, sutun_say, otur_tip)
                    if kapasite <= 0:
                        print(f"[SKIP] {derslik_adi} kapasite=0 -> atlanıyor.")
                        continue

                    # Bu derslik için atanacak öğrenci listesini oluştur (atanmamış olanlardan kapasite kadar)
                    atanacaklar = []
                    # Basit ve hızlı: sırayla ileriye doğru bak
                    while len(atanacaklar) < kapasite and ogr_index < len(tum_ogrenciler):
                        ogr_id, ad = tum_ogrenciler[ogr_index]
                        ogr_index += 1
                        if ogr_id not in atanmis:
                            atanacaklar.append((ogr_id, ad))

                    # Eğer sıranın sonuna geldik ama hâlâ kapasite boşsa,
                    # baştan bir tarama yapıp (atanmamış kalanlar) dolduralım:
                    # 🔁 Eğer hala kapasite boşsa, sadece yerleşmemiş öğrenciler arasından devam et
                    if len(atanacaklar) < kapasite:
                        kalan_ogrenciler = [
                            (oid, ad) for oid, ad in tum_ogrenciler if oid not in atanmis]
                        for ogr_id, ad in kalan_ogrenciler:
                            if len(atanacaklar) >= kapasite:
                                break
                            atanacaklar.append((ogr_id, ad))

                    if not atanacaklar:
                        print(
                            f"[BİTTİ] {ders_adi} için atanacak öğrenci kalmadı.")
                        continue

                    # Koltuk üret ve INSERT
                    koltuklar = seat_generator(
                        sira_say or 0, sutun_say or 0, otur_tip)
                    eklenen = 0
                    for (ogr_id, ad_soyad) in atanacaklar:
                        try:
                            sira, sutun = next(koltuklar)
                        except StopIteration:
                            # Koltuklar bitti, kapasite yanlış hesaplanmış olabilir
                            break

                        cur.execute("""
                            INSERT INTO oturma_plani (sinav_id, ogrenci_id, derslik_adi, sira, sutun)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT DO NOTHING;
                        """, (sinav_id, ogr_id, derslik_adi, sira, sutun))
                        atanmis.add(ogr_id)
                        toplam_atanan_ogr += 1
                        eklenen += 1

                    print(
                        f"[ATAMA] ders={ders_adi} | sinav_id={sinav_id} | derslik={derslik_adi} | eklenen={eklenen}/{kapasite}")
                    # 🔒 Yerleştirilen öğrenciler listeden çıkarılsın
                    tum_ogrenciler = [
                        (oid, ad) for oid, ad in tum_ogrenciler if oid not in atanmis]

                    # Eğer tüm öğrenciler yerleştiyse bu ders için döngüyü bitirebiliriz
                    if len(atanmis) >= len(tum_ogrenciler):
                        print(
                            f"[OK] {ders_adi} için TÜM öğrenciler yerleştirildi ({len(atanmis)}/{len(tum_ogrenciler)}).")

                # Ders bazında özet
                if len(atanmis) < len(tum_ogrenciler):
                    kalan = len(tum_ogrenciler) - len(atanmis)
                    print(
                        f"[UYARI] {ders_adi}: {kalan} öğrenci kapasite yetersizliği nedeniyle atanamadı.")
                else:
                    print(
                        f"[DER S-OK] {ders_adi}: {len(atanmis)} öğrenci yerleşti.")

                toplam_islenen_ders += 1

            conn.commit()
            conn.close()

            QMessageBox.information(
                self, "Tamamlandı",
                f"{toplam_islenen_ders} ders için oturma planı oluşturuldu.\n"
                f"Toplam atanan öğrenci: {toplam_atanan_ogr}"
            )
            print(
                f"[OK] {toplam_islenen_ders} ders işlendi, toplam {toplam_atanan_ogr} atama yapıldı.")

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(
                self, "Hata", f"Oturma planları oluşturulamadı:\n{e}")

        # --- Tüm sınavlar için oturma planı oluşturma tamamlandıktan sonra ---
        print("\n[DOĞRULUK KONTROLÜ] Öğrenci yerleşim sayıları doğrulanıyor...")

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # Her ders için kontrol
            cur.execute("""
                SELECT d.ders_id, d.ders_adi, COUNT(DISTINCT od.ogrenci_id) AS toplam_ogrenci
                FROM ders d
                JOIN ogrenci_ders od ON d.ders_id = od.ders_id
                GROUP BY d.ders_id, d.ders_adi;
            """)
            ders_list = cur.fetchall()

            for ders_id, ders_adi, toplam_ogr in ders_list:
                # Bu dersin tüm sınavlarını bul
                cur.execute("""
                    SELECT s.sinav_id 
                    FROM sinav s
                    WHERE s.ders_id = %s;
                """, (ders_id,))
                sinavlar = [r[0] for r in cur.fetchall()]

                if not sinavlar:
                    continue

                # Oturma planındaki toplam öğrenci sayısı
                cur.execute("""
                    SELECT COUNT(DISTINCT ogrenci_id)
                    FROM oturma_plani
                    WHERE sinav_id = ANY(%s);
                """, (sinavlar,))
                yerlesen = cur.fetchone()[0] or 0

                # Karşılaştırma
                if yerlesen == toplam_ogr:
                    print(
                        f"[OK] {ders_adi} → {yerlesen}/{toplam_ogr} öğrenci yerleşti ✅")
                else:
                    fark = toplam_ogr - yerlesen
                    print(
                        f"[UYARI] {ders_adi} → {yerlesen}/{toplam_ogr} yerleşti ❗ Eksik: {fark}")

            conn.close()

        except Exception as e:
            print("[HATA] Yerleşim kontrolü sırasında hata oluştu:", e)

    def pdf_olustur(self, sinav_id, ders_adi):
        """Seçili derse ait oturma düzenlerini PDF olarak kaydeder."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        import os

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 1️⃣ Derse ait tüm derslikleri al
            cur.execute("""
                SELECT DISTINCT op.derslik_adi
                FROM oturma_plani op
                JOIN sinav s ON s.sinav_id = op.sinav_id
                WHERE s.sinav_id = %s
                ORDER BY op.derslik_adi;
            """, (sinav_id,))
            derslikler = [r[0] for r in cur.fetchall()]

            if not derslikler:
                QMessageBox.warning(
                    self, "Uyarı", "Bu derse ait oturma planı bulunamadı.")
                return

            # PDF yolu
            file_name = f"oturma_plani_{ders_adi.replace(' ', '_')}.pdf"
            pdf_yol = os.path.join(os.getcwd(), file_name)

            doc = SimpleDocTemplate(pdf_yol, pagesize=A4)
            elements = []
            styles = getSampleStyleSheet()

            for derslik in derslikler:
                # 2️⃣ Her derslik için başlık
                elements.append(
                    Paragraph(f"<b>Oturma Planı - {ders_adi}</b>", styles["Title"]))
                elements.append(
                    Paragraph(f"Derslik: {derslik}", styles["Heading3"]))
                elements.append(Spacer(1, 8))

                # 3️⃣ Oturma planı satırlarını çek
                cur.execute("""
                    SELECT sira, sutun, o.ad_soyad, o.ogrenci_no
                    FROM oturma_plani op
                    JOIN ogrenci o ON o.ogrenci_id = op.ogrenci_id
                    WHERE op.sinav_id = %s AND op.derslik_adi = %s
                    ORDER BY op.sira, op.sutun;
                """, (sinav_id, derslik))
                rows = cur.fetchall()

                if not rows:
                    elements.append(
                        Paragraph("⚠️ Bu derslik için oturma kaydı bulunamadı.", styles["Normal"]))
                    elements.append(Spacer(1, 12))
                    continue

                # 4️⃣ Tablo oluştur
                data = [["Sıra", "Sütun", "Öğrenci No", "Ad Soyad"]]
                for sira, sutun, ad, no in rows:
                    data.append([sira, sutun, no, ad])

                table = Table(data, colWidths=[25*mm, 25*mm, 40*mm, 70*mm])
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]))

                elements.append(table)
                elements.append(Spacer(1, 18))
                elements.append(Paragraph("<hr/>", styles["Normal"]))

            conn.close()
            doc.build(elements)

            QMessageBox.information(
                self, "Başarılı", f"PDF oluşturuldu:\n{pdf_yol}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Hata", f"PDF oluşturulamadı:\n{e}")

    def pdf_secim_penceresi(self):
        """PDF oluşturulacak dersi seçmek için pencere açar."""
        try:
            dialog = QDialog(self)
            dialog.setWindowTitle("📄 PDF İçin Ders Seçimi")
            dialog.resize(400, 200)

            vbox = QVBoxLayout(dialog)

            combo = QComboBox()
            vbox.addWidget(QLabel("PDF oluşturulacak dersi seç:"))
            vbox.addWidget(combo)

            # 🔹 Sadece sınavı olan dersleri getir
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute("""
                SELECT DISTINCT d.ders_id, d.ders_adi
                FROM ders d
                JOIN sinav s ON d.ders_id = s.ders_id
                ORDER BY d.ders_adi;
            """)
            for ders_id, ders_adi in cur.fetchall():
                combo.addItem(ders_adi, ders_id)
            conn.close()

            # 🔸 Görsel dahil etme seçeneği
            self.chk_gorsel = QCheckBox("Sınıf düzeni görselini PDF'e ekle")
            self.chk_gorsel.setChecked(True)  # varsayılan: işaretli
            vbox.addWidget(self.chk_gorsel)

            # 🔸 PDF oluştur butonu
            btn_olustur = QPushButton("📄 PDF Oluştur")
            btn_olustur.setStyleSheet("font-weight: bold; padding: 6px;")
            btn_olustur.clicked.connect(
                lambda: self.pdf_olustur(
                    combo.currentData(),
                    combo.currentText(),
                    self.chk_gorsel.isChecked()
                )
            )
            vbox.addWidget(btn_olustur)

            dialog.exec()

        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"PDF seçim penceresi açılamadı:\n{e}")

    def pdf_olustur(self, ders_id, ders_adi, gorsel_ekle=False):
        """Seçilen derse ait TÜM dersliklerin oturma planlarını tek PDF'e kaydeder.
        gorsel_ekle=True ise her dersliğin QGraphicsScene görüntüsü de PDF'e eklenir."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
            Image as RLImage, PageBreak
        )
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from PySide6.QtWidgets import QGraphicsScene
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtCore import Qt
        from PIL import Image
        import os
        import tempfile

        pdfmetrics.registerFont(TTFont('Arial', 'C:/Windows/Fonts/arial.ttf'))
        pdfmetrics.registerFont(
            TTFont('Arial-Bold', 'C:/Windows/Fonts/arialbd.ttf'))

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # Derse ait sınav ve derslikler
            cur.execute("""
                SELECT DISTINCT s.sinav_id, op.derslik_adi
                FROM sinav s
                JOIN oturma_plani op ON s.sinav_id = op.sinav_id
                WHERE s.ders_id = %s
                ORDER BY op.derslik_adi;
            """, (ders_id,))
            kayitlar = cur.fetchall()

            if not kayitlar:
                QMessageBox.warning(
                    self, "Uyarı", f"{ders_adi} dersine ait oturma planı bulunamadı.")
                return

            pdf_yol = os.path.join(
                os.getcwd(), f"oturma_plani_{ders_adi.replace(' ', '_')}.pdf")
            doc = SimpleDocTemplate(pdf_yol, pagesize=A4)
            elements, tmp_images = [], []
            styles = getSampleStyleSheet()
            for s in ("Normal", "Title", "Heading3"):
                styles[s].fontName = "Arial"

            tmp_dir = tempfile.mkdtemp(prefix="oturma_pdf_")

            for idx, (sinav_id, derslik_adi) in enumerate(kayitlar):
                elements += [
                    Paragraph(
                        f"<b>Oturma Planı - {ders_adi}</b>", styles["Title"]),
                    Paragraph(f"Derslik: {derslik_adi}", styles["Heading3"]),
                    Spacer(1, 8)
                ]

                cur.execute("""
                    SELECT op.sira, op.sutun, o.ogrenci_no, o.ad_soyad
                    FROM oturma_plani op
                    JOIN ogrenci o ON o.ogrenci_id = op.ogrenci_id
                    WHERE op.sinav_id = %s AND op.derslik_adi = %s
                    ORDER BY op.sira, op.sutun;
                """, (sinav_id, derslik_adi))
                rows = cur.fetchall()

                if not rows:
                    elements += [Paragraph("⚠️ Bu derslik için kayıt bulunamadı.",
                                           styles["Normal"]), Spacer(1, 12)]
                else:
                    data = [["Sıra", "Sütun", "Öğrenci No", "Ad Soyad"]
                            ] + [list(map(str, r)) for r in rows]
                    table = Table(data, colWidths=[25*mm, 25*mm, 40*mm, 70*mm])
                    table.setStyle(TableStyle([
                        ("FONTNAME", (0, 0), (-1, -1), "Arial"),
                        ("FONTNAME", (0, 0), (-1, 0), "Arial-Bold"),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER")
                    ]))
                    elements += [table, Spacer(1, 10)]

                # 🔹 Görsel ekleme
                if gorsel_ekle:
                    try:
                        # Derslik ID bul
                        cur.execute(
                            "SELECT derslik_id FROM derslik WHERE derslik_adi = %s;", (derslik_adi,))
                        row = cur.fetchone()
                        derslik_id = row[0] if row else None
                        print(
                            f"[DEBUG] {derslik_adi} için derslik_id={derslik_id}")

                        scene = QGraphicsScene()
                        self.derslik_penceresi.oturma_duzeni_ciz(
                            derslik_id, scene)
                        self.ogrenci_bilgileri_ekle(
                            scene, sinav_id, derslik_adi)
                        scene.setSceneRect(scene.itemsBoundingRect())

                        img_path = os.path.join(tmp_dir, f"{derslik_adi}.png")
                        size = scene.sceneRect().size().toSize()
                        w, h = max(800, size.width()), max(500, size.height())

                        image = QImage(w, h, QImage.Format_ARGB32)
                        image.fill(Qt.white)
                        p = QPainter(image)
                        scene.render(p)
                        p.end()
                        image.save(img_path)
                        tmp_images.append(img_path)
                        print(f"[DEBUG] PNG kaydedildi: {img_path}")

                        # --- 📏 Otomatik ölçekleme ---
                        max_w, max_h = A4  # sayfa boyutu (595 x 842 pt)
                        with Image.open(img_path) as im:
                            img_w, img_h = im.size
                        scale = min((max_w - 80) / img_w,
                                    (max_h - 150) / img_h)
                        new_w, new_h = img_w * scale, img_h * scale

                        elements += [RLImage(img_path, width=new_w,
                                             height=new_h), Spacer(1, 12)]

                    except Exception as ge:
                        print(
                            f"[UYARI] Görsel eklenemedi ({derslik_adi}): {ge}")

                if idx < len(kayitlar) - 1:
                    elements.append(PageBreak())

            conn.close()
            doc.build(elements)

            # Geçici dosyaları temizle
            for p in tmp_images:
                try:
                    if os.path.exists(p):
                        os.remove(p)
                except:
                    pass
            try:
                os.rmdir(tmp_dir)
            except:
                pass

            QMessageBox.information(
                self, "Başarılı", f"PDF oluşturuldu:\n{pdf_yol}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Hata", f"PDF oluşturulamadı:\n{e}")
