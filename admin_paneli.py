# -*- coding: utf-8 -*-
import psycopg2
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QMessageBox, QComboBox
)
from PySide6.QtGui import QFont

from bolum_penceresi import BolumPenceresi
from derslik_penceresi import DerslikPenceresi


# ------------------ Veritabanı Bağlantısı ------------------
def get_db_connection():
    try:
        conn = psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432"
        )
        conn.autocommit = True
        return conn
    except Exception as e:
        QMessageBox.critical(None, "Veritabanı Hatası",
                             f"Bağlantı kurulamadı:\n{e}")
        return None


# ------------------ Admin Paneli ------------------
class AdminPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.rol = "Admin"
        self.setWindowTitle("Sınav Takvimi - Admin Paneli")
        self.setGeometry(200, 200, 600, 550)

        ana_layout = QVBoxLayout()

        # Başlık
        baslik = QLabel("👑 Admin Paneli")
        baslik.setFont(QFont("Arial", 16, QFont.Bold))
        ana_layout.addWidget(baslik)

        bilgi = QLabel(
            "Admin olarak tüm bölümlere erişebilir, kullanıcıları ve koordinatörleri yönetebilirsin."
        )
        bilgi.setWordWrap(True)
        ana_layout.addWidget(bilgi)

        # 🔹 1️⃣ Bölümler alanı
        ana_layout.addWidget(QLabel("📘 Bölümler:"))
        self.ekle_bolum_listesi(ana_layout)

        # 🔹 2️⃣ Yeni Koordinatör Ekleme Alanı
        ana_layout.addWidget(QLabel("\n👤 Yeni Koordinatör Ekle"))
        self.ekle_koordinator_formu(ana_layout)

        # 🔹 3️⃣ Çıkış Butonu
        cikis_btn = QPushButton("🚪 Çıkış Yap")
        cikis_btn.clicked.connect(self.close)
        ana_layout.addWidget(cikis_btn)

        self.setLayout(ana_layout)
        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------ Bölüm Listesi ------------------

    def ekle_bolum_listesi(self, ana_layout):
        conn = get_db_connection()
        if not conn:
            ana_layout.addWidget(QLabel("⚠️ Bölümler alınamadı."))
            return

        try:
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute(
                "SELECT bolum_id, bolum_adi FROM bolum ORDER BY bolum_id;")
            bolumler = cur.fetchall()
            cur.close()
        except Exception as e:
            ana_layout.addWidget(QLabel(f"[UYARI] Bölümler alınamadı:\n{e}"))
            conn.close()
            return
        conn.close()

        # Her bölüm için satır düzeni
        for bolum_id, bolum_adi in bolumler:
            satir_layout = QHBoxLayout()
            lbl = QLabel(f"🏛️ {bolum_adi}")
            lbl.setFont(QFont("Arial", 11, QFont.Bold))
            satir_layout.addWidget(lbl)

            # 🔸 Bölümü koordinatör gibi görüntüle
            goruntule_btn = QPushButton(
                "👀 Bölümü Görüntüle (Koordinatör Olarak)")
            goruntule_btn.clicked.connect(
                lambda _, bid=bolum_id: self.bolum_penceresini_ac(
                    bid, "admin_koordinator")
            )
            satir_layout.addWidget(goruntule_btn)

            # 🔸 Derslik Girişi butonu
            derslik_btn = QPushButton("🏫 Derslik Girişi")
            derslik_btn.clicked.connect(
                lambda _, bid=bolum_id: self.derslik_penceresini_ac(bid))
            satir_layout.addWidget(derslik_btn)

            ana_layout.addLayout(satir_layout)

    # ------------------ Bölüm Penceresini Aç ------------------
    def bolum_penceresini_ac(self, bolum_id, rol="admin_koordinator"):
        """Admin isterse bir bölümü koordinatör görünümünde açabilir."""
        try:
            self.bolum_penceresi = BolumPenceresi(bolum_id, rol=rol)
            self.bolum_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Bölüm penceresi açılamadı:\n{e}")

    # ------------------ Derslik Penceresini Aç ------------------
    def derslik_penceresini_ac(self, bolum_id=None):
        try:
            self.derslik_penceresi = DerslikPenceresi(
                bolum_id, rol=self.rol)
            self.derslik_penceresi.derslik_eklendi.connect(
                self.derslik_eklendi_handler)
            self.derslik_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Derslik penceresi açılamadı:\n{e}")

    def derslik_eklendi_handler(self):
        # Derslik eklenince menüleri anında aç
        for buton in self.findChildren(QPushButton):
            if any(txt in buton.text() for txt in ["Ders Listesi", "Öğrenci Listesi", "Sınav Planlama"]):
                buton.setEnabled(True)
        QMessageBox.information(
            self, "Bilgi", "Yeni derslik eklendi, menüler aktifleşti 🎉")

    # ------------------ Koordinatör Ekleme Formu ------------------
    def ekle_koordinator_formu(self, ana_layout):
        form_layout = QVBoxLayout()

        self.ad_input = QLineEdit()
        self.ad_input.setPlaceholderText("Ad")
        form_layout.addWidget(self.ad_input)

        self.soyad_input = QLineEdit()
        self.soyad_input.setPlaceholderText("Soyad")
        form_layout.addWidget(self.soyad_input)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("E-posta")
        form_layout.addWidget(self.email_input)

        self.sifre_input = QLineEdit()
        self.sifre_input.setPlaceholderText("Şifre")
        self.sifre_input.setEchoMode(QLineEdit.Password)
        form_layout.addWidget(self.sifre_input)

        # 🔸 Bölüm Seçimi
        self.bolum_combo = QComboBox()
        conn = get_db_connection()
        if conn:
            try:
                cur = conn.cursor()
                cur.execute("SET search_path TO bilgisayar;")
                cur.execute(
                    "SELECT bolum_id, bolum_adi FROM bolum ORDER BY bolum_id;")
                bolumler = cur.fetchall()
                cur.close()
                for bolum_id, bolum_adi in bolumler:
                    self.bolum_combo.addItem(bolum_adi, bolum_id)
            except Exception as e:
                QMessageBox.warning(self, "Uyarı", f"Bölümler alınamadı:\n{e}")
            finally:
                conn.close()
        form_layout.addWidget(self.bolum_combo)

        ekle_btn = QPushButton("➕ Koordinatör Ekle")
        ekle_btn.clicked.connect(self.koordinator_ekle)
        form_layout.addWidget(ekle_btn)

        ana_layout.addLayout(form_layout)

    # ------------------ Yeni Koordinatör Ekle ------------------
    def koordinator_ekle(self):
        ad = self.ad_input.text().strip()
        soyad = self.soyad_input.text().strip()
        email = self.email_input.text().strip()
        sifre = self.sifre_input.text().strip()
        bolum_id = self.bolum_combo.currentData()

        if not (ad and soyad and email and sifre):
            QMessageBox.warning(self, "Uyarı", "Lütfen tüm alanları doldurun!")
            return

        conn = get_db_connection()
        if not conn:
            return

        try:
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            cur.execute("""
                INSERT INTO kullanici (ad, soyad, email, sifre_hash, rol, bolum_id)
                VALUES (%s, %s, %s, %s, %s, %s);
            """, (ad, soyad, email, sifre, "koordinator", bolum_id))
            conn.commit()
            cur.close()

            QMessageBox.information(
                self, "Başarılı", "✅ Koordinatör başarıyla eklendi!")

            self.ad_input.clear()
            self.soyad_input.clear()
            self.email_input.clear()
            self.sifre_input.clear()

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Koordinatör eklenemedi:\n{e}")
        finally:
            conn.close()
