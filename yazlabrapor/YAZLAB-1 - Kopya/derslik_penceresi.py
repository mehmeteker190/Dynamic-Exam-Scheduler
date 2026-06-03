# -*- coding: utf-8 -*-
# Derslik Yönetim Ekranı — sinyal entegre + sağlam sürüm
# PySide6 + psycopg2

import sys
import psycopg2
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QLineEdit,
    QHBoxLayout, QFormLayout, QComboBox, QSpinBox, QTableWidget, QTableWidgetItem,
    QMessageBox, QDialog, QGraphicsScene, QGraphicsView
)
from PySide6.QtGui import QFont, QColor, QBrush, QPen, QPainter
from PySide6.QtCore import Qt, Signal


# -------------------------- VERİTABANI -----------------------------


def get_db_connection():
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432"
    )


SCHEMA = "bilgisayar"


def get_bolum_adi(conn, bolum_id: int) -> str:
    """Bölüm adını döndürür."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT bolum_adi FROM {SCHEMA}.bolum WHERE bolum_id=%s;", (bolum_id,))
            row = cur.fetchone()
            return row[0] if row else f"#{bolum_id}"
    except Exception:
        return f"#{bolum_id}"

# -------------------------- ANA PENCERE -----------------------------


class DerslikPenceresi(QWidget):
    derslik_eklendi = Signal()

    def __init__(self, bolum_id: int, rol="koordinator"):
        super().__init__()
        self.bolum_id = bolum_id
        self.scene = QGraphicsScene(self)
        self.rol = rol

        # (sira, sutun, seat_idx) -> (x,y,w,h)
        self.seat_map = {}
        self.koltuk_per_desk = 2           # 2 ya da 3; çizimde güncellenir
        self.layout = {
            "masa_w": 45,
            "masa_h": 25,
            "spacing_y": 10,
            "koridor_x": 25,
            "bas_y": 240,
            "pencere_genisligi": 900
        }

        self.setWindowTitle("🏫 Derslik Yönetimi")
        self.setGeometry(250, 200, 1100, 700)

        root = QVBoxLayout()
        title = QLabel("🏫 Derslik Girişi ve Görselleştirme")
        title.setFont(QFont("Arial", 18, QFont.Bold))
        root.addWidget(title)

        # Bölüm adını al
        try:
            conn = get_db_connection()
            conn.autocommit = True
            bolum_adi = get_bolum_adi(conn, self.bolum_id)
            conn.close()
        except Exception:
            bolum_adi = f"#{self.bolum_id}"

        bolum_lbl = QLabel(f"📚 Bölüm: {bolum_adi} (ID={self.bolum_id})")
        bolum_lbl.setStyleSheet("color:#2c3e50; margin-bottom:6px;")
        bolum_lbl.setFont(QFont("Arial", 11))
        root.addWidget(bolum_lbl)

        # ---------- Form ----------
        form = QFormLayout()
        self.txt_derslik_kodu = QLineEdit()
        self.txt_derslik_kodu.setPlaceholderText("Örn: B201, D-3, LAB-A")

        self.txt_derslik_adi = QLineEdit()
        self.txt_derslik_adi.setPlaceholderText("Örn: B Blok 201 No'lu Sınıf")

        self.spn_kapasite = QSpinBox()
        self.spn_kapasite.setRange(1, 5000)

        self.spn_sira = QSpinBox()
        self.spn_sira.setRange(1, 100)

        self.spn_sutun = QSpinBox()
        self.spn_sutun.setRange(1, 100)

        self.cmb_oturma = QComboBox()
        self.cmb_oturma.addItems(["2'li", "3'lü"])

        form.addRow("🆔 Derslik Kodu:", self.txt_derslik_kodu)
        form.addRow("🏷️ Derslik Adı:", self.txt_derslik_adi)
        form.addRow("👥 Kapasite:", self.spn_kapasite)
        form.addRow("↕️ Boyuna Sıra (Satır):", self.spn_sira)
        form.addRow("↔️ Enine Sıra (Sütun):", self.spn_sutun)
        form.addRow("🪑 Sıra Yapısı:", self.cmb_oturma)
        root.addLayout(form)

        def _recalc_capacity():
            per = 3 if self.cmb_oturma.currentText().startswith("3") else 2
            cap = self.spn_sira.value() * self.spn_sutun.value() * per
            self.spn_kapasite.setValue(max(1, cap))

        self.spn_sira.valueChanged.connect(_recalc_capacity)
        self.spn_sutun.valueChanged.connect(_recalc_capacity)
        self.cmb_oturma.currentIndexChanged.connect(_recalc_capacity)

        # ---------- Butonlar ----------
        btnbar = QHBoxLayout()
        self.btn_ekle = QPushButton("➕ Ekle / Güncelle")
        self.btn_ekle.clicked.connect(self.derslik_ekle_guncelle)
        self.btn_sil = QPushButton("🗑️ Sil")
        self.btn_sil.clicked.connect(self.derslik_sil)
        self.btn_listele = QPushButton("📋 Listele")
        self.btn_listele.clicked.connect(self.derslikleri_getir)
        self.btn_ara = QPushButton("🔍 Ara (ID ile)")
        self.btn_ara.clicked.connect(self.derslik_ara)

        self.txt_ara = QLineEdit()
        self.txt_ara.setPlaceholderText("Derslik ID gir...")

        btnbar.addWidget(self.btn_ekle)
        btnbar.addWidget(self.btn_sil)
        btnbar.addWidget(self.btn_listele)
        btnbar.addWidget(self.txt_ara)
        btnbar.addWidget(self.btn_ara)
        root.addLayout(btnbar)

        # ---------- Tablo ----------
        self.table = QTableWidget()
        root.addWidget(self.table)

        # tabloya çift tıklama
        self.table.itemDoubleClicked.connect(self._show_oturma_duzeni)

        self.setLayout(root)
        self.derslikleri_getir()

        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------------------------------------------------------

    def _show_oturma_duzeni(self):
        """Tabloda seçili dersliğin düzenini yeni pencerede göster."""
        r = self.table.currentRow()
        if r < 0:
            return
        derslik_id = int(self.table.item(r, 0).text())
        self.oturma_duzeni_ciz(derslik_id)

    # ------------------------------------------------------------------
    def _fill_form_from_row(self):
        """Satıra çift tıklayınca formu doldur."""
        r = self.table.currentRow()
        if r < 0:
            return
        self.txt_ara.setText(self.table.item(r, 0).text())
        self.txt_derslik_kodu.setText(self.table.item(r, 1).text())
        self.txt_derslik_adi.setText(self.table.item(r, 2).text())
        self.spn_kapasite.setValue(int(self.table.item(r, 3).text()))
        self.spn_sira.setValue(int(self.table.item(r, 4).text()))
        self.spn_sutun.setValue(int(self.table.item(r, 5).text()))
        self.cmb_oturma.setCurrentText(self.table.item(r, 6).text())

        derslik_id = int(self.table.item(r, 0).text())
        self.oturma_duzeni_ciz(derslik_id)

    # ------------------------------------------------------------------
    def derslikleri_getir(self):
        """Tüm derslikleri listele."""
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT derslik_id, COALESCE(derslik_kodu,''), derslik_adi,
                           kapasite, sira_sayisi, sutun_sayisi, oturma_tipi
                    FROM {SCHEMA}.derslik
                    WHERE bolum_id = %s
                    ORDER BY derslik_id ASC;
                """, (self.bolum_id,))
                rows = cur.fetchall()
            conn.close()

            self.table.setRowCount(len(rows))
            self.table.setColumnCount(7)
            self.table.setHorizontalHeaderLabels(
                ["ID", "Derslik Kodu", "Derslik Adı",
                    "Kapasite", "Satır", "Sütun", "Sıra Yapısı"]
            )
            for i, row in enumerate(rows):
                for j, val in enumerate(row):
                    self.table.setItem(i, j, QTableWidgetItem(str(val)))

        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Derslikler getirilemedi:\n{e}")

    # ------------------------------------------------------------------
    def derslik_ekle_guncelle(self):
        """Yeni derslik ekle veya güncelle."""
        kod = self.txt_derslik_kodu.text().strip()
        adi = self.txt_derslik_adi.text().strip()
        kapasite = self.spn_kapasite.value()
        sira = self.spn_sira.value()
        sutun = self.spn_sutun.value()
        oturma = self.cmb_oturma.currentText()

        if not adi or not kod:
            QMessageBox.warning(self, "Eksik Bilgi",
                                "Derslik kodu ve adı boş olamaz!")
            return

        try:
            conn = get_db_connection()
            conn.autocommit = False

            with conn.cursor() as cur:
                cur.execute(f"""
                    INSERT INTO {SCHEMA}.derslik
                        (bolum_id, derslik_kodu, derslik_adi, kapasite,
                         sira_sayisi, sutun_sayisi, oturma_tipi)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (bolum_id, derslik_kodu) DO UPDATE
                    SET derslik_adi = EXCLUDED.derslik_adi,
                        kapasite = EXCLUDED.kapasite,
                        sira_sayisi = EXCLUDED.sira_sayisi,
                        sutun_sayisi = EXCLUDED.sutun_sayisi,
                        oturma_tipi = EXCLUDED.oturma_tipi;
                """, (self.bolum_id, kod, adi, kapasite, sira, sutun, oturma))

            conn.commit()
            conn.close()
            QMessageBox.information(
                self, "Başarılı", "✅ Derslik eklendi veya güncellendi.")
            self.derslikleri_getir()
            self.derslik_eklendi.emit()

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            QMessageBox.critical(
                self, "Hata", f"Derslik eklenemedi/güncellenemedi:\n{e}")
        finally:
            try:
                conn.close()
            except Exception:
                pass

    # ------------------------------------------------------------------
    def derslik_sil(self):
        """Seçili veya ID girilen dersliği sil."""
        id_text = self.txt_ara.text().strip()
        if not id_text and self.table.currentRow() == -1:
            QMessageBox.warning(
                self, "Uyarı", "Silmek için ID gir veya tabloda satır seç.")
            return

        derslik_id = id_text if id_text else self.table.item(
            self.table.currentRow(), 0).text()
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {SCHEMA}.derslik WHERE derslik_id = %s;", (derslik_id,))
            conn.commit()
            conn.close()
            QMessageBox.information(
                self, "Silindi", f"🗑️ Derslik ID={derslik_id} silindi.")
            self.derslikleri_getir()
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Derslik silinemedi:\n{e}")

    # ------------------------------------------------------------------
            # ------------------------------------------------------------------
    def derslik_ara(self):
        """ID'ye göre ara ve oturma düzenini çiz + pencereyi aç."""
        derslik_id_text = self.txt_ara.text().strip()
        if not derslik_id_text:
            QMessageBox.warning(self, "Uyarı", "Lütfen derslik ID girin.")
            return

        try:
            derslik_id = int(derslik_id_text)
        except ValueError:
            QMessageBox.warning(self, "Uyarı", "Geçerli bir sayı girin.")
            return

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(f"""
                SELECT derslik_kodu, derslik_adi, kapasite, sira_sayisi, sutun_sayisi, oturma_tipi
                FROM {SCHEMA}.derslik
                WHERE derslik_id = %s;
            """, (derslik_id,))
            row = cur.fetchone()
            conn.close()

            if not row:
                QMessageBox.information(
                    self, "Sonuç", f"Derslik ID={derslik_id} bulunamadı.")
                return

            kod, adi, kapasite, sira, sutun, oturma_tipi = row
            # Bilgileri ekrana yaz (etiket, log, vs.)
            print(f"Derslik bulundu: {kod} ({adi}), kapasite={kapasite}")

            # 🎯 Oturma düzenini göster
            self.sinif_duzeni_goster(derslik_id)

        except Exception as e:
            QMessageBox.critical(
                self, "Hata", f"Derslik aranırken hata oluştu:\n{e}")

    # ------------------------------------------------------------------
    def sinif_duzeni_goster(self, derslik_id: int):
        """Seçilen dersliğin oturma düzenini gerçek pencere içinde gösterir."""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QGraphicsView
        from PySide6.QtGui import QPainter

        dialog = QDialog(self)
        dialog.setWindowTitle(f"🪑 Derslik Oturma Düzeni — ID: {derslik_id}")
        dialog.resize(1000, 700)
        vbox = QVBoxLayout(dialog)

        from PySide6.QtWidgets import QGraphicsScene
        scene = QGraphicsScene()

        # Mevcut çizim fonksiyonunu kullan
        self.oturma_duzeni_ciz(derslik_id, scene)

        view = QGraphicsView(scene)
        view.setRenderHint(QPainter.Antialiasing, True)
        view.setStyleSheet("background-color: #f4f4f4; border: none;")
        vbox.addWidget(view)

        dialog.exec()

    def oturma_duzeni_ciz(self, derslik_id: int, scene=None):
        """Veritabanından derslik düzenini alır ve verilen sahneye çizer (doğru eksen, dinamik ölçekli, ortalanmış)."""
        print(f"[DEBUG] oturma_duzeni_ciz çağrıldı -> derslik_id={derslik_id}")

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(f"""
                SELECT derslik_kodu, derslik_adi, sira_sayisi, sutun_sayisi, oturma_tipi, kapasite
                FROM {SCHEMA}.derslik
                WHERE derslik_id = %s;
            """, (derslik_id,))
            row = cur.fetchone()
            conn.close()

            if not row:
                print(f"[!] Derslik ID={derslik_id} bulunamadı.")
                return
            kod, adi, sira, sutun, oturma_tipi, kapasite = row

        except Exception as e:
            print(f"[DB Hata] {e}")
            return

        # Eğer sahne dışarıdan verilmemişse kendi sahnesini oluştur
        if scene is None:
            scene = QGraphicsScene()
        scene.clear()
        self.scene = scene

        # ---- Dinamik ölçekleme ----
        from PySide6.QtWidgets import QApplication
        ekran = QApplication.primaryScreen().geometry()
        ekran_genislik = ekran.width()
        ekran_yukseklik = ekran.height()

        base_w, base_h = 1920, 1080
        scale_x = ekran_genislik / base_w
        scale_y = ekran_yukseklik / base_h
        scale = ((scale_x + scale_y) / 2) * 1.25  # %25 ek büyütme

        # ---- Düzen parametreleri ----
        tip = str(oturma_tipi).lower().replace("'", "").replace(" ", "")
        if "3" in tip:
            self.koltuk_per_desk = 3
            aktif_koltuklar = [0, 2]  # orta boş
        else:
            self.koltuk_per_desk = 2
            aktif_koltuklar = [0]     # sağ boş

        masa_rengi = QColor(200, 255, 200)
        pen, brush = QPen(Qt.black), QBrush(masa_rengi)

        masa_w = int(45 * scale)
        masa_h = int(25 * scale)
        spacing_y = int(15 * scale)
        koridor_x = int(60 * scale)
        bas_y = int(150 * scale)
        penc_gen = ekran_genislik * 0.9  # ekranın %90'ını kullan

        # 🔄 Eksen düzeltmesi
        temp = sira
        sira = sutun
        sutun = temp

        toplam_genislik = sutun * (masa_w * self.koltuk_per_desk + koridor_x)

        # 🔹 Eğer toplam genişlik ekranın %90’ından fazlaysa ölçeği küçült
        max_gen = ekran_genislik * 0.9
        if toplam_genislik > max_gen:
            oran = max_gen / toplam_genislik
            masa_w = int(masa_w * oran)
            masa_h = int(masa_h * oran)
            koridor_x = int(koridor_x * oran)
            spacing_y = int(spacing_y * oran)
            toplam_genislik = sutun * \
                (masa_w * self.koltuk_per_desk + koridor_x)

        offset_x = max((penc_gen - toplam_genislik) / 2, 20)
        offset_y = (ekran_yukseklik - (sira * (masa_h + spacing_y))) / 3

        self.seat_map = {}

        # ---- Masalar ve koltuklar ----
        for i in range(sira):
            for j in range(sutun):
                x = offset_x + j * (masa_w * self.koltuk_per_desk + koridor_x)
                y = offset_y + i * (masa_h + spacing_y)
                scene.addRect(x, y, masa_w * self.koltuk_per_desk,
                              masa_h, pen, brush)

                for seat_idx in range(self.koltuk_per_desk):
                    seat_x = x + seat_idx * masa_w
                    rx, ry, rw, rh = seat_x + 5, y + 5, masa_w - 10, masa_h - 10

                    # 🔹 3'lü sıralarda orta koltuk boş
                    if self.koltuk_per_desk == 3 and seat_idx == 1:
                        continue

                    # 🔹 2'li sıralarda sağ koltuk boş
                    if self.koltuk_per_desk == 2 and seat_idx == 1:
                        continue

                    scene.addRect(rx, ry, rw, rh, QPen(Qt.gray))
                    self.seat_map[(j + 1, i + 1, seat_idx)] = (rx, ry, rw, rh)

        # ---- Tahta ekle ----
        tahta_w, tahta_h = int(600 * scale), int(40 * scale)
        tahta_x = (penc_gen - tahta_w) / 2
        tahta_y = max(offset_y - (100 * scale), 50)
        scene.addRect(tahta_x, tahta_y, tahta_w, tahta_h,
                      QPen(Qt.black), QBrush(Qt.white))
        text_font = QFont("Arial", int(14 * scale), QFont.Bold)
        text = scene.addText("Sınıf Tahtası", text_font)
        text.setDefaultTextColor(Qt.black)
        text.setPos(tahta_x + tahta_w / 2 -
                    (90 * scale), tahta_y + (8 * scale))

        scene.setSceneRect(0, 0, penc_gen + 100, offset_y +
                           (sira * (masa_h + spacing_y)) + 200)
        print(f"[OK] {adi} oturma düzeni çizildi (doğru eksen).")

        return scene

    def get_scene(self):
        """Oluşturduğumuz QGraphicsScene'i dışarıya erişilebilir yapmak"""
        print(f"scene: {self.scene}")
        return self.scene

    def get_seat_map(self):
        # dışarıya kopya verelim; yanlışlıkla bozulmasın
        return dict(self.seat_map)

    def get_koltuk_sayisi(self):
        return int(self.koltuk_per_desk)


# -------------------------------------------------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = DerslikPenceresi(bolum_id=1)
    w.show()
    sys.exit(app.exec())
