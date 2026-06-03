# -*- coding: utf-8 -*-
import sys
import psycopg2
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton,
    QLineEdit, QMessageBox, QVBoxLayout
)

from PySide6.QtGui import QFont

# Diğer ekranları içe aktar
from admin_paneli import AdminPanel
from bolum_penceresi import BolumPenceresi


# --------------------- VERİTABANI BAĞLANTISI ---------------------
def get_db_connection():
    """PostgreSQL bağlantısını döndürür."""
    try:
        return psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",  # kendi şifren
            host="localhost",
            port="5432"
        )
    except Exception as e:
        print(" Veritabanı bağlantı hatası:", e)
        return None


# --------------------- GİRİŞ EKRANI ---------------------
class GirisEkrani(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎓 Dinamik Sınav Takvimi - Giriş")
        self.setGeometry(500, 300, 400, 250)

        layout = QVBoxLayout()

        baslik = QLabel("Sınav Takvimi Giriş Ekranı")
        baslik.setFont(QFont("Arial", 14, QFont.Bold))
        baslik.setObjectName("titleLabel")

        layout.addWidget(baslik)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("E-posta")
        layout.addWidget(self.email_input)

        self.sifre_input = QLineEdit()
        self.sifre_input.setPlaceholderText("Şifre")
        self.sifre_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.sifre_input)

        giris_btn = QPushButton("Giriş Yap")
        giris_btn.clicked.connect(self.giris_yap)
        layout.addWidget(giris_btn)

        self.setLayout(layout)

    # ------------------------------------------------------------

    def giris_yap(self):
        conn = get_db_connection()
        if not conn:
            QMessageBox.critical(self, "Hata", "Veritabanına bağlanılamadı!")
            return

        email, sifre = self.email_input.text(), self.sifre_input.text()
        cur = conn.cursor()
        cur.execute("SET search_path TO bilgisayar;")

        # 🔹 Rol ve bolum_id birlikte çekiyoruz
        cur.execute("""
            SELECT rol, bolum_id 
            FROM kullanici 
            WHERE email=%s AND sifre_hash=%s;
        """, (email, sifre))

        sonuc = cur.fetchone()
        conn.close()

        if not sonuc:
            QMessageBox.warning(self, "Hata", "E-posta veya şifre hatalı!")
            return

        rol, bolum_id = sonuc[0], sonuc[1]

        QMessageBox.information(
            self, "Başarılı", f"Giriş başarılı! Rol: {rol}")

        # 🔸 Rol kontrolü
        if rol == "admin":
            from admin_paneli import AdminPanel
            self.panel = AdminPanel()
            self.panel.show()
            self.close()

        elif rol == "koordinator":
            from bolum_penceresi import BolumPenceresi
            self.panel = BolumPenceresi(bolum_id, rol="koordinator")
            self.panel.show()
            self.close()

        else:
            QMessageBox.warning(self, "Uyarı", f"Bilinmeyen rol: {rol}")


# --------------------- UYGULAMA BAŞLAT ---------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    with open("style.qss", "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())
    pencere = GirisEkrani()
    pencere.show()
    sys.exit(app.exec())
