# -*- coding: utf-8 -*-
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QDateEdit, QCheckBox, QComboBox,
    QSpinBox, QGroupBox, QMessageBox, QHeaderView, QLineEdit
)
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QFont
import psycopg2


def get_db_connection():
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432"
    )


class KisitlarPenceresi(QWidget):
    def __init__(self, bolum_id, rol="koordinator"):
        super().__init__()
        self.bolum_id = bolum_id
        self.rol = rol
        self.setWindowTitle("⚙️ Kısıtlar ve Ayarlar")
        self.setGeometry(250, 250, 900, 650)

        ana = QVBoxLayout()
        baslik = QLabel("⚙️ Sınav Programı Kısıtları")
        baslik.setFont(QFont("Arial", 14, QFont.Bold))
        ana.addWidget(baslik)

        # --- 1️⃣ Ders Seçimi ---
        grp_ders = QGroupBox(
            "1️⃣ Ders Seçimi (Programa dahil olmaması istenen dersleri işaretleyin)")
        v1 = QVBoxLayout()

        btn_layout = QHBoxLayout()
        self.btn_tumunu_sec = QPushButton("Tümünü Seç")
        self.btn_tumunu_kaldir = QPushButton("Tümünü Kaldır")
        btn_layout.addWidget(self.btn_tumunu_sec)
        btn_layout.addWidget(self.btn_tumunu_kaldir)
        v1.addLayout(btn_layout)

        self.table_dersler = QTableWidget()
        self.table_dersler.setColumnCount(2)
        self.table_dersler.setHorizontalHeaderLabels(["Çıkar", "Ders Adı"])
        self.table_dersler.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v1.addWidget(self.table_dersler)
        grp_ders.setLayout(v1)
        ana.addWidget(grp_ders)

        self._dersleri_yukle()
        self.btn_tumunu_sec.clicked.connect(self.tumunu_sec)
        self.btn_tumunu_kaldir.clicked.connect(self.tumunu_kaldir)

        # --- 2️⃣ Günler ve Tarih Aralığı ---
        grp_tarih = QGroupBox("2️⃣ Sınav Tarihleri ve Günleri")
        v2 = QVBoxLayout()

        h_tarih = QHBoxLayout()
        self.date_basla = QDateEdit(QDate.currentDate())
        self.date_bit = QDateEdit(QDate.currentDate().addDays(7))
        for d in [self.date_basla, self.date_bit]:
            d.setCalendarPopup(True)
        h_tarih.addWidget(QLabel("Başlangıç:"))
        h_tarih.addWidget(self.date_basla)
        h_tarih.addWidget(QLabel("Bitiş:"))
        h_tarih.addWidget(self.date_bit)
        v2.addLayout(h_tarih)

        v2.addWidget(QLabel("❌ Sınav yapılmayacak günleri işaretleyin:"))
        gun_adlari = ["Pazartesi", "Salı", "Çarşamba",
                      "Perşembe", "Cuma", "Cumartesi", "Pazar"]
        self.gun_checkboxlar = []
        h_gunler = QHBoxLayout()
        for gun in gun_adlari:
            chk = QCheckBox(gun)
            chk.setChecked(gun in ["Cumartesi", "Pazar"])
            self.gun_checkboxlar.append(chk)
            h_gunler.addWidget(chk)
        v2.addLayout(h_gunler)
        grp_tarih.setLayout(v2)
        ana.addWidget(grp_tarih)

        # --- 3️⃣ Sınav Türü ---
        grp_tur = QGroupBox(
            "3️⃣ Sınav Türü (Bu takvim hangi sınav türüne ait?)")
        v3 = QHBoxLayout()
        self.cmb_tur = QComboBox()
        self.cmb_tur.addItems(["Vize", "Final", "Bütünleme"])
        self.cmb_tur.setCurrentText("Vize")  # varsayılan
        v3.addWidget(QLabel("Tür:"))
        v3.addWidget(self.cmb_tur)
        grp_tur.setLayout(v3)
        ana.addWidget(grp_tur)

        # --- 4️⃣ Varsayılan Süre ---
        grp_sure = QGroupBox("4️⃣ Varsayılan Süre")
        v4 = QHBoxLayout()
        self.spn_sure = QSpinBox()
        self.spn_sure.setRange(30, 180)
        self.spn_sure.setValue(75)
        v4.addWidget(QLabel("Varsayılan süre (dk):"))
        v4.addWidget(self.spn_sure)
        grp_sure.setLayout(v4)
        ana.addWidget(grp_sure)

        # --- 5️⃣ Bekleme Süresi ---
        grp_bekleme = QGroupBox("5️⃣ Bekleme Süresi")
        v5 = QHBoxLayout()
        self.spn_bekleme = QSpinBox()
        self.spn_bekleme.setRange(0, 60)
        self.spn_bekleme.setValue(15)
        v5.addWidget(QLabel("Sınavlar arası bekleme süresi (dk):"))
        v5.addWidget(self.spn_bekleme)
        grp_bekleme.setLayout(v5)
        ana.addWidget(grp_bekleme)

        # --- 6️⃣ Ders Bazlı Süre Ayarları ---
        grp_ders_sure = QGroupBox("6️⃣ Ders Bazlı Süre Ayarları")
        v6 = QVBoxLayout()

        # 🔍 Arama kutusu
        self.arama_input = QLineEdit()
        self.arama_input.setPlaceholderText(
            "Ders adını yazın (örnek: Veri Yapıları)...")
        v6.addWidget(self.arama_input)

        # 🎯 Sonuç göstergesi
        self.lbl_sonuc = QLabel("Bir ders adı yazın.")
        self.lbl_sonuc.setStyleSheet("font-style: italic; color: gray;")
        v6.addWidget(self.lbl_sonuc)

        # 🕒 Süre seçici (başta pasif)
        self.spin_sure = QSpinBox()
        self.spin_sure.setRange(30, 300)
        self.spin_sure.setEnabled(False)
        v6.addWidget(self.spin_sure)

        # 💾 Güncelle butonu (başta pasif)
        self.btn_sure_guncelle = QPushButton("Süreyi Güncelle")
        self.btn_sure_guncelle.setEnabled(False)
        v6.addWidget(self.btn_sure_guncelle)

        # 🔗 Layout’u tamamla
        grp_ders_sure.setLayout(v6)
        ana.addWidget(grp_ders_sure)

        # --- 🔗 Sinyalleri bağla ---
        self.arama_input.textChanged.connect(self.ders_ara)
        self.btn_sure_guncelle.clicked.connect(self.sure_guncelle_buton)

        # --- 💾 Kaydet ve 📅 Program Butonları ---
        h_butonlar = QHBoxLayout()
        self.btn_kaydet = QPushButton("💾 Kısıtları Kaydet")
        self.btn_kaydet.clicked.connect(self.kisitlari_kaydet)
        self.btn_program = QPushButton("📅 Sınav Programını Oluştur")
        self.btn_program.clicked.connect(self.program_olustur)
        h_butonlar.addWidget(self.btn_kaydet)
        h_butonlar.addWidget(self.btn_program)
        ana.addLayout(h_butonlar)

        self.setLayout(ana)
        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------ Dersleri DB'den çek ------------------

    def _dersleri_yukle(self):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute(
                "SELECT ders_id, ders_adi FROM ders WHERE bolum_id=%s ORDER BY ders_adi;", (self.bolum_id,))
            rows = cur.fetchall()
            conn.close()

            self.table_dersler.setRowCount(len(rows))
            for i, (did, ad) in enumerate(rows):
                chk = QCheckBox()
                chk.setChecked(False)
                self.table_dersler.setCellWidget(i, 0, chk)
                self.table_dersler.setItem(i, 1, QTableWidgetItem(ad))
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Ders listesi alınamadı:\n{e}")

    # ------------------ Toplu seçim ------------------
    def tumunu_sec(self):
        for i in range(self.table_dersler.rowCount()):
            cb = self.table_dersler.cellWidget(i, 0)
            if cb:
                cb.setChecked(True)

    def tumunu_kaldir(self):
        for i in range(self.table_dersler.rowCount()):
            cb = self.table_dersler.cellWidget(i, 0)
            if cb:
                cb.setChecked(False)

    # ------------------ 💾 Kısıtları Kaydet ------------------
    def kisitlari_kaydet(self):
        # Dersleri kontrol et, eğer hiç ders seçilmediyse uyarı ver
        ders_listesi = [self.table_dersler.item(i, 1).text()
                        for i in range(self.table_dersler.rowCount())
                        if not self.table_dersler.cellWidget(i, 0).isChecked()]

        if not ders_listesi:
            QMessageBox.warning(
                self, "Uyarı", "Hiçbir ders seçilmedi! En az bir ders dahil edilmelidir.")
            return

        self.kisit_verileri = {
            "dersler": ders_listesi,
            "baslangic": self.date_basla.date().toString("yyyy-MM-dd"),
            "bitis": self.date_bit.date().toString("yyyy-MM-dd"),
            "kapali_gunler": [chk.text() for chk in self.gun_checkboxlar if chk.isChecked()],
            "sinav_turu": self.cmb_tur.currentText(),
            "sure": self.spn_sure.value(),
            "bekleme": self.spn_bekleme.value()
        }

        QMessageBox.information(
            self, "Kaydedildi",
            f"Kısıtlar başarıyla kaydedildi.\n\n"
            f"📘 Tür: {self.kisit_verileri['sinav_turu']}\n"
            f"🕓 Süre: {self.kisit_verileri['sure']} dk\n"
            f"⏳ Bekleme: {self.kisit_verileri['bekleme']} dk\n"
            f"📅 Tarih: {self.kisit_verileri['baslangic']} -> {self.kisit_verileri['bitis']}"
        )

    # ------------------ 📅 Program Oluştur ------------------
    def program_olustur(self):
        try:
            from sinav_planlama_penceresi import SinavPlanlamaPenceresi
            if not hasattr(self, "kisit_verileri"):
                QMessageBox.warning(
                    self, "Uyarı", "Önce kısıtları kaydetmelisiniz!")
                return
            self.planlama = SinavPlanlamaPenceresi(self.kisit_verileri)
            self.planlama.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Sınav planı başlatılamadı:\n{e}")

    def ders_ara(self, metin):
        """Ders adıyla arama yapar ve sonucu gösterir."""
        metin = metin.strip().lower()
        if not metin:
            self.lbl_sonuc.setText("Bir ders adı yazın.")
            self.spin_sure.setEnabled(False)
            self.btn_sure_guncelle.setEnabled(False)
            return

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute("""
                SELECT d.ders_id, d.ders_adi, COALESCE(s.sure, 75)
                FROM ders d
                LEFT JOIN sinav s ON d.ders_id = s.ders_id
                WHERE LOWER(d.ders_adi) LIKE %s
                LIMIT 1;
            """, (f"%{metin}%",))
            row = cur.fetchone()
            conn.close()

            if row:
                self.secili_ders_id = row[0]
                self.lbl_sonuc.setText(f"{row[1]} (şu anki süre: {row[2]} dk)")
                self.spin_sure.setValue(row[2])
                self.spin_sure.setEnabled(True)
                self.btn_sure_guncelle.setEnabled(True)
            else:
                self.lbl_sonuc.setText("❌ Ders bulunamadı.")
                self.spin_sure.setEnabled(False)
                self.btn_sure_guncelle.setEnabled(False)

        except Exception as e:
            print("[HATA][ders_ara]:", e)
            self.lbl_sonuc.setText(f"Hata: {e}")
            self.spin_sure.setEnabled(False)
            self.btn_sure_guncelle.setEnabled(False)

    def sure_guncelle_buton(self):
        """Süreyi günceller — varsa tüm kayıtları değiştirir, yoksa yeni ekler."""
        try:
            if not hasattr(self, "secili_ders_id"):
                QMessageBox.warning(self, "Uyarı", "Önce bir ders seçin.")
                return

            yeni_sure = self.spin_sure.value()
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 1️⃣ Güncelle
            cur.execute("""
                UPDATE sinav
                SET sure = %s
                WHERE ders_id = %s;
            """, (yeni_sure, self.secili_ders_id))
            updated = cur.rowcount

            # 2️⃣ Eğer hiç satır yoksa ekle
            if updated == 0:
                cur.execute("""
                    INSERT INTO sinav (ders_id, tarih, saat, sure)
                    VALUES (%s, CURRENT_DATE, '10:00', %s);
                """, (self.secili_ders_id, yeni_sure))
                print(
                    f"[INFO] Yeni sınav eklendi (ders_id={self.secili_ders_id})")

            conn.commit()
            conn.close()

            QMessageBox.information(
                self,
                "Başarılı",
                f"Dersin süresi {yeni_sure} dk olarak güncellendi ({updated} kayıt etkilendi)."
            )

        except Exception as e:
            QMessageBox.warning(self, "Hata", str(e))
