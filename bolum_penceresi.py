# -*- coding: utf-8 -*-
import psycopg2
import pandas as pd
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QFileDialog, QTableWidget, QTableWidgetItem, QMessageBox
)
from PySide6.QtGui import QFont

# 🧩 Alt pencereler
from derslik_penceresi import DerslikPenceresi
from ders_yukle_penceresi import DersYuklePenceresi
from ogrenci_yukle_penceresi import OgrenciYuklePenceresi
from sinav_planlama_penceresi import SinavPlanlamaPenceresi
from ogrenci_listesi_menu import OgrenciListesiPenceresi
from ders_listesi_menu import DersListesiPenceresi
from kisitlar_penceresi import KisitlarPenceresi
from oturma_plani_penceresi import OturmaPlaniPenceresi
from datetime import datetime


SCHEMA = "bilgisayar"

# ------------------ Veritabanı bağlantısı ------------------


def get_db_connection():
    try:
        return psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432"
        )
    except Exception as e:
        print("❌ Veritabanı hatası:", e)
        return None


# ------------------ Bölüm Penceresi ------------------
class BolumPenceresi(QWidget):
    def __init__(self, bolum_id=None, rol="admin"):
        super().__init__()
        self.bolum_id = bolum_id
        self.rol = rol

        self.setWindowTitle("Bölüm Yönetimi")
        self.setGeometry(250, 250, 700, 520)

        ana_layout = QVBoxLayout()

        baslik = QLabel("🏛️ Bölüm Yönetim Paneli")
        baslik.setFont(QFont("Arial", 14, QFont.Bold))
        ana_layout.addWidget(baslik)

        # ----------- ADMIN GÖRÜNÜMÜ -----------
        if self.rol == "admin":
            self.tablo = QTableWidget()
            self.tablo.setColumnCount(2)
            self.tablo.setHorizontalHeaderLabels(["Bölüm ID", "Bölüm Adı"])
            ana_layout.addWidget(self.tablo)

            ekle_layout = QHBoxLayout()
            self.bolum_adi_input = QLineEdit()
            self.bolum_adi_input.setPlaceholderText("Yeni bölüm adı giriniz")
            ekle_layout.addWidget(self.bolum_adi_input)

            ekle_btn = QPushButton("Ekle")
            ekle_btn.clicked.connect(self.bolum_ekle)
            ekle_layout.addWidget(ekle_btn)
            ana_layout.addLayout(ekle_layout)

            buton_layout = QHBoxLayout()
            yenile_btn = QPushButton("Yenile")
            yenile_btn.clicked.connect(self.verileri_yukle)
            buton_layout.addWidget(yenile_btn)

            sil_btn = QPushButton("Seçili Bölümü Sil")
            sil_btn.clicked.connect(self.bolum_sil)
            buton_layout.addWidget(sil_btn)
            ana_layout.addLayout(buton_layout)

            self.verileri_yukle()

        # ----------- KOORDİNATÖR GÖRÜNÜMÜ -----------
        elif self.rol in ("koordinator", "admin_koordinator"):
            self.bolum_label = QLabel()
            self.bolum_label.setFont(QFont("Arial", 12, QFont.Bold))
            ana_layout.addWidget(self.bolum_label)
            self.bolum_bilgisi_getir()

            # --- İşlem Butonları ---
            islem_layout = QVBoxLayout()

            # 🏫 DERSLİK YÖNETİMİ
            self.derslik_btn = QPushButton("🏫 Derslik Yönetimi")
            self.derslik_btn.clicked.connect(self.derslik_penceresini_ac)
            islem_layout.addWidget(self.derslik_btn)

            # 📘 DERS LİSTESİ YÜKLE
            self.ders_btn = QPushButton("📘 Ders Listesi Yükle")
            self.ders_btn.clicked.connect(self.ders_yukle_penceresini_ac)
            islem_layout.addWidget(self.ders_btn)

            # 👩‍🎓 ÖĞRENCİ LİSTESİ YÜKLE
            self.ogrenci_btn = QPushButton("👩‍🎓 Öğrenci Listesi Yükle")
            self.ogrenci_btn.clicked.connect(self.ogrenci_yukle_penceresini_ac)
            islem_layout.addWidget(self.ogrenci_btn)

            # 📅 SINAV PROGRAMI OLUŞTUR (başta gizli)
            self.sinav_programi_btn = QPushButton("📅 Sınav Programı Oluştur")
            self.sinav_programi_btn.setVisible(False)
            self.sinav_programi_btn.clicked.connect(
                self.sinav_planlama_penceresini_ac)
            islem_layout.addWidget(self.sinav_programi_btn)

            self.oturma_plani_btn = QPushButton("🪑 Oturma Planı")
            self.oturma_plani_btn.clicked.connect(
                self.oturma_plani_penceresini_ac)
            # sınav planı sonrası aktif olabilir
            self.oturma_plani_btn.setVisible(True)
            islem_layout.addWidget(self.oturma_plani_btn)

            # 🗂️ ÖĞRENCİ LİSTESİ MENÜSÜ
            ogrenci_liste_btn = QPushButton("🗂️ Öğrenci Listesi Menüsü")
            ogrenci_liste_btn.clicked.connect(
                self.ogrenci_listesi_penceresini_ac)
            islem_layout.addWidget(ogrenci_liste_btn)

            # 📚 DERS LİSTESİ MENÜSÜ
            ders_liste_btn = QPushButton("📚 Ders Listesi Menüsü")
            ders_liste_btn.clicked.connect(self.ders_listesi_penceresini_ac)
            islem_layout.addWidget(ders_liste_btn)

            self.btn_excel = QPushButton("📤 Sınav Programını Excel'e Aktar")
            self.btn_excel.clicked.connect(self.excele_aktar)
            islem_layout.addWidget(self.btn_excel)

            # 🔄 Durumu Yenile (gizli buton – debug için istersen göster)
            self.yenile_durum_btn = QPushButton("🔄 Excel Durumunu Yenile")
            self.yenile_durum_btn.clicked.connect(
                self.guncelle_sinav_programi_butonu)
            self.yenile_durum_btn.setVisible(False)  # istersen True yap
            islem_layout.addWidget(self.yenile_durum_btn)

            ana_layout.addLayout(islem_layout)

            # ⚠️ DERSLİK KONTROLÜ
            if not self.derslik_var_mi(self.bolum_id):
                self.ders_btn.setEnabled(False)
                self.ogrenci_btn.setEnabled(False)
                self.sinav_programi_btn.setEnabled(False)
                QMessageBox.warning(
                    self,
                    "Uyarı",
                    "Bu bölüm için henüz derslik bilgisi girilmemiş.\n"
                    "Lütfen önce en az bir derslik ekleyin.\n\n"
                    "Ders ve öğrenci yükleme menüleri bu işlemden sonra aktif olacaktır."
                )
            else:
                # Derslik varsa Excel durumuna göre 'Sınav Programı' butonunu yönet
                self.guncelle_sinav_programi_butonu()

        self.setLayout(ana_layout)
        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------ Yardımcı DB kontrolleri ------------------

    @staticmethod
    def derslik_var_mi(bolum_id: int) -> bool:
        """Belirtilen bölümde en az 1 derslik olup olmadığını kontrol eder."""
        try:
            conn = get_db_connection()
            if not conn:
                return False
            cur = conn.cursor()
            cur.execute(f"SET search_path TO {SCHEMA};")
            cur.execute(
                "SELECT COUNT(*) FROM derslik WHERE bolum_id = %s;", (bolum_id,))
            sayi = cur.fetchone()[0]
            conn.close()
            return sayi > 0
        except Exception as e:
            print("❌ Derslik kontrolü hatası:", e)
            return False

    def ders_var_mi(self) -> bool:
        """Bu bölüm için ders listesi yüklenmiş mi?"""
        try:
            conn = get_db_connection()
            if not conn:
                return False
            cur = conn.cursor()
            cur.execute(f"SET search_path TO {SCHEMA};")
            cur.execute(
                "SELECT COUNT(*) FROM ders WHERE bolum_id = %s;", (self.bolum_id,))
            sayi = cur.fetchone()[0]
            conn.close()
            return sayi > 0
        except Exception as e:
            print("❌ Ders kontrolü hatası:", e)
            return False

    def ogrenci_var_mi(self) -> bool:
        """Bu bölüm için öğrenci listesi yüklenmiş mi?"""
        try:
            conn = get_db_connection()
            if not conn:
                return False
            cur = conn.cursor()
            cur.execute(f"SET search_path TO {SCHEMA};")
            cur.execute(
                "SELECT COUNT(*) FROM ogrenci WHERE bolum_id = %s;", (self.bolum_id,))
            sayi = cur.fetchone()[0]
            conn.close()
            return sayi > 0
        except Exception as e:
            print("❌ Öğrenci kontrolü hatası:", e)
            return False

    def guncelle_sinav_programi_butonu(self):
        """Excel'ler yüklendiyse 'Sınav Programı Oluştur' butonunu görünür yap."""
        if not self.bolum_id:
            self.sinav_programi_btn.setVisible(False)
            return

        ders_ok = self.ders_var_mi()
        ogr_ok = self.ogrenci_var_mi()

        # Ders/Öğrenci butonlarını da derslik durumuna göre aç/kapat
        derslik_ok = self.derslik_var_mi(self.bolum_id)
        self.ders_btn.setEnabled(derslik_ok)
        self.ogrenci_btn.setEnabled(derslik_ok)

        hazir = ders_ok and ogr_ok and derslik_ok
        self.sinav_programi_btn.setVisible(hazir)
        self.sinav_programi_btn.setEnabled(hazir)

        # İstersen bilgi mesajı
        # if hazir:
        #     QMessageBox.information(self, "Hazır", "Excel yüklemeleri tamam. Sınav programını oluşturabilirsiniz.")

    # ------------------ ADMIN ------------------
    def verileri_yukle(self):
        conn = get_db_connection()
        if not conn:
            QMessageBox.critical(self, "Hata", "Veritabanına bağlanılamadı!")
            return

        cur = conn.cursor()
        cur.execute(f"SET search_path TO {SCHEMA};")
        cur.execute("SELECT bolum_id, bolum_adi FROM bolum ORDER BY bolum_id;")
        veriler = cur.fetchall()
        conn.close()

        self.tablo.setRowCount(len(veriler))
        for i, satir in enumerate(veriler):
            self.tablo.setItem(i, 0, QTableWidgetItem(str(satir[0])))
            self.tablo.setItem(i, 1, QTableWidgetItem(satir[1]))

    def bolum_ekle(self):
        bolum_adi = self.bolum_adi_input.text().strip()
        if not bolum_adi:
            QMessageBox.warning(self, "Uyarı", "Bölüm adı boş olamaz!")
            return

        conn = get_db_connection()
        if not conn:
            QMessageBox.critical(self, "Hata", "Veritabanına bağlanılamadı!")
            return

        cur = conn.cursor()
        cur.execute(f"SET search_path TO {SCHEMA};")
        cur.execute("INSERT INTO bolum (bolum_adi) VALUES (%s);", (bolum_adi,))
        conn.commit()
        conn.close()

        self.bolum_adi_input.clear()
        QMessageBox.information(self, "Başarılı", "Bölüm eklendi!")
        self.verileri_yukle()

    def bolum_sil(self):
        secili_satir = self.tablo.currentRow()
        if secili_satir == -1:
            QMessageBox.warning(self, "Uyarı", "Silmek için bir satır seçin!")
            return

        bolum_id = self.tablo.item(secili_satir, 0).text()
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(f"SET search_path TO {SCHEMA};")
        cur.execute("DELETE FROM bolum WHERE bolum_id = %s;", (bolum_id,))
        conn.commit()
        conn.close()

        QMessageBox.information(self, "Silindi", "Bölüm silindi!")
        self.verileri_yukle()

    # ------------------ KOORDİNATÖR ------------------
    def bolum_bilgisi_getir(self):
        if not self.bolum_id:
            self.bolum_label.setText("Bölüm bilgisi bulunamadı.")
            return

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(f"SET search_path TO {SCHEMA};")
        cur.execute(
            "SELECT bolum_adi FROM bolum WHERE bolum_id = %s;", (self.bolum_id,))
        sonuc = cur.fetchone()
        conn.close()

        if sonuc:
            self.bolum_label.setText(f"📘 Bölüm: {sonuc[0]}")
        else:
            self.bolum_label.setText("Bölüm bulunamadı.")

    # ------------------ ALT PENCERELER ------------------
    def derslik_penceresini_ac(self):
        try:
            self.derslik_penceresi = DerslikPenceresi(
                self.bolum_id, rol=self.rol)
            # Derslik eklenince ders/öğrenci butonlarını tekrar değerlendir
            if hasattr(self.derslik_penceresi, "derslik_eklendi"):
                self.derslik_penceresi.derslik_eklendi.connect(
                    self.guncelle_sinav_programi_butonu)
            self.derslik_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Derslik penceresi açılamadı:\n{e}")

    def ders_yukle_penceresini_ac(self):
        try:
            self.ders_yukle_penceresi = DersYuklePenceresi(
                self.bolum_id, rol=self.rol)
            # Yükleme penceresi tamam sinyali gönderiyorsa yakala
            if hasattr(self.ders_yukle_penceresi, "yukleme_bitti"):
                self.ders_yukle_penceresi.yukleme_bitti.connect(
                    self.guncelle_sinav_programi_butonu)
            self.ders_yukle_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Ders yükleme penceresi açılamadı:\n{e}")

    def ogrenci_yukle_penceresini_ac(self):
        try:
            self.ogrenci_yukle_penceresi = OgrenciYuklePenceresi(
                self.bolum_id, rol=self.rol)
            if hasattr(self.ogrenci_yukle_penceresi, "yukleme_bitti"):
                self.ogrenci_yukle_penceresi.yukleme_bitti.connect(
                    self.guncelle_sinav_programi_butonu)
            self.ogrenci_yukle_penceresini_ac_last = True
            self.ogrenci_yukle_penceresini_ac = self.ogrenci_yukle_penceresi.show
            self.ogrenci_yukle_penceresini_ac()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Öğrenci yükleme penceresi açılamadı:\n{e}")

    def sinav_planlama_penceresini_ac(self):
        try:
            # Buton görünürse zaten ders/öğrenci/ derslik tamamdır
            self.sinav_penceresi = SinavPlanlamaPenceresi(
                self.bolum_id, rol=self.rol)
            self.sinav_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Sınav planlama penceresi açılamadı:\n{e}")

    def ogrenci_listesi_penceresini_ac(self):
        try:
            self.ogrenci_penceresi = OgrenciListesiPenceresi()
            self.ogrenci_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Öğrenci Listesi Menüsü açılamadı:\n{e}")

    def ders_listesi_penceresini_ac(self):
        try:
            self.ders_liste_penceresi = DersListesiPenceresi()
            self.ders_liste_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Ders Listesi Menüsü açılamadı:\n{e}")
    from kisitlar_penceresi import KisitlarPenceresi

    def sinav_planlama_penceresini_ac(self):
        try:
            self.kisit_penceresi = KisitlarPenceresi(
                self.bolum_id, rol=self.rol)
            self.kisit_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Kısıtlar penceresi açılamadı:\n{e}")
    # ------------------ OTURMA PLANI PENCERESİ ------------------

    def oturma_plani_penceresini_ac(self):
        try:
            # Burada bolum_id parametresini geçmeniz gerekiyor
            self.oturma_penceresi = OturmaPlaniPenceresi(self.bolum_id)
            self.oturma_penceresi.show()
        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Oturma Planı penceresi açılamadı:\n{e}")

    def excele_aktar(self):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            cur.execute("""
                SELECT 
                    COALESCE(d.sinif, 0) AS sinif,
                    s.tarih,
                    s.saat,
                    d.ders_adi,
                    dl.derslik_adi,
                    s.sure
                FROM sinav s
                JOIN ders d ON s.ders_id = d.ders_id
                JOIN sinav_derslik sd ON s.sinav_id = sd.sinav_id
                JOIN derslik dl ON sd.derslik_id = dl.derslik_id
                WHERE d.bolum_id = %s
                ORDER BY d.sinif, s.tarih, s.saat;
            """, (self.bolum_id,))
            rows = cur.fetchall()
            conn.close()

            if not rows:
                QMessageBox.information(
                    self, "Bilgi", "Bu bölüme ait sınav bulunamadı.")
                return

            yol, _ = QFileDialog.getSaveFileName(
                self, "Excel'e Kaydet", "bolum_sinav_programi.xlsx", "Excel (*.xlsx)"
            )
            if not yol:
                return

            import pandas as pd
            from datetime import datetime

            with pd.ExcelWriter(yol, engine="xlsxwriter") as writer:
                workbook = writer.book
                ws = workbook.add_worksheet("Sınav Programı")
                writer.sheets["Sınav Programı"] = ws

                # 🎨 Biçimler
                title_fmt = workbook.add_format({
                    "bold": True, "font_size": 16, "align": "center",
                    "valign": "vcenter", "font_color": "#1F4E78"
                })
                header_fmt = workbook.add_format({
                    "bold": True, "align": "center", "valign": "vcenter",
                    "bg_color": "#305496", "font_color": "white", "border": 1
                })
                cell_fmt = workbook.add_format({
                    "border": 1, "align": "center", "valign": "vcenter"
                })
                date_fmt = workbook.add_format({
                    "border": 1, "align": "center", "valign": "vcenter",
                    "num_format": "dd.mm.yyyy"
                })
                time_fmt = workbook.add_format({
                    "border": 1, "align": "center", "valign": "vcenter",
                    "num_format": "hh:mm"
                })
                sinif_fmt = workbook.add_format({
                    "bold": True, "font_color": "#1F4E78",
                    "bg_color": "#D9E1F2", "align": "center",
                    "valign": "vcenter", "border": 1
                })
                altbilgi_fmt = workbook.add_format({
                    "italic": True, "font_color": "#666666", "align": "right"
                })

                # 🏷️ Başlık
                ws.merge_range("A1:F1", "Sınav Programı", title_fmt)
                ws.set_row(0, 30)

                # 🧩 Tablo başlıkları
                headers = ["Sınıf", "Tarih", "Saat",
                           "Ders Adı", "Derslik", "Süre (dk)"]
                ws.write_row(1, 0, headers, header_fmt)
                ws.set_row(1, 25)

                # 📏 Sütun genişlikleri
                ws.set_column("A:A", 10)
                ws.set_column("B:B", 14)
                ws.set_column("C:C", 12)
                ws.set_column("D:D", 30)
                ws.set_column("E:E", 20)
                ws.set_column("F:F", 12)

                # 📚 Verileri yaz
                row_idx = 2
                current_sinif = None

                for sinif, tarih, saat, ders, derslik, sure in rows:
                    # Yeni sınıf başlığı
                    if sinif != current_sinif:
                        ws.merge_range(row_idx, 0, row_idx, 5,
                                       f"{sinif}. Sınıf", sinif_fmt)
                        current_sinif = sinif
                        row_idx += 1

                    # Satır verileri
                    ws.write(row_idx, 0, f"{sinif}", cell_fmt)
                    # Tarih biçimi (datetime dönüştürme güvenliğiyle)
                    try:
                        tarih_dt = pd.to_datetime(tarih)
                        ws.write_datetime(row_idx, 1, tarih_dt, date_fmt)
                    except Exception:
                        ws.write(row_idx, 1, str(tarih), cell_fmt)

                    ws.write(row_idx, 2, str(saat), time_fmt)
                    ws.write(row_idx, 3, ders, cell_fmt)
                    ws.write(row_idx, 4, derslik, cell_fmt)
                    ws.write(row_idx, 5, str(sure), cell_fmt)
                    row_idx += 1

                # ✨ Altbilgi
                ws.merge_range(
                    row_idx + 1, 0, row_idx + 1, 5,
                    f"Oluşturulma tarihi: {datetime.now().strftime('%d.%m.%Y %H:%M')} | "
                    f"YAZLAB-1 Sınav Yönetim Sistemi",
                    altbilgi_fmt
                )

                # 🧭 Filtre ve sabit başlık (scroll sabitleme)
                ws.autofilter(1, 0, row_idx - 1, 5)
                ws.freeze_panes(2, 0)

            QMessageBox.information(
                self, "Başarılı",
                f"Biçimli ve profesyonel sınav programı oluşturuldu:\n{yol}"
            )

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Excel oluşturulamadı:\n{e}")
