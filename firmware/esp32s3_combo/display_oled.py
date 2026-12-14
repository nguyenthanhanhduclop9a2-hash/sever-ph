# ==========================================================
# SMART SOIL ADVISOR — DRIVER MAN HINH OLED (SSD1306 / SH1106, I2C)
# MicroPython — ESP32-S3 Combo
# ----------------------------------------------------------
# Ho tro module OLED I2C pho bien: 0.96" 128x64 hoac 0.91" 128x32,
# 4 chan: VCC (3V3), GND, SCL, SDA. Dia chi I2C thuong la 0x3C
# (mot so loai la 0x3D — driver tu quet va doi dia chi phu hop).
# Neu man hinh trang/loan voi ban cu (v1.1): module la SH1106 — v1.2 da ve theo
# che do trang cho ca hai loai chip nen khong con loi nay; chip="sh1106"/
# "ssd1306" trong OLED_CFG chi quyet dinh le cot 2px cho dung vi tri
# (dat sai loai chip chu van doc duoc, chi le 2 px).
# v1.3: sua dung dinh dang pixel RAM cua OLED = MONO_VLSB (1 byte = 8 diem anh
# xep DOC trong 1 trang). Ban truoc dung MONO_HLSB (xep ngang) nen moi byte
# bi hoan doi ngang-doc -> chu nhiem ky tu, khong phai loi chip hay loi day.
# Giao dien giong display_st7789.py (clear/text/show_lines/blit) nen
# main.py dung chung ca hai driver; chi khac mau sac la den-trang (1 bit).
# Font 8x8 ASCII: 16 ky tu/dong (128 px) — khong hien thi duoc dau tieng
# Viet; firmware chinh da tu bo dau truoc khi ve (ham bo_dau trong main.py).
# ==========================================================

import framebuf
import time
from machine import I2C, Pin


class OLED:
    def __init__(self, i2c_id=0, sda=41, scl=42, w=128, h=64, addr=0x3C,
                 chip="ssd1306", baud=400_000):
        self.w = w
        self.h = h
        self.pages = h // 8
        self.addr = addr
        self.chip = str(chip).lower()
        self.i2c = I2C(i2c_id, freq=baud, sda=Pin(sda), scl=Pin(scl))
        # Quet I2C: neu khong thay dia chi yeu cau thi thu dia chi phu thong dung
        quet = self.i2c.scan()
        if self.addr not in quet:
            dia_chi_phu = 0x3D if self.addr == 0x3C else 0x3C
            if dia_chi_phu in quet:
                self.addr = dia_chi_phu
            else:
                raise OSError("Khong thay OLED tren I2C (quet: %s)"
                              % [hex(x) for x in quet])
        self.buf = bytearray(w * h // 8)
        # MONO_VLSB = dung dinh dang RAM cua SSD1306/SH1106: bo dem chia theo
        # trang (8 dong pixel), moi byte = 8 diem anh mot cot, bit 0 = diem tren.
        self.fb = framebuf.FrameBuffer(self.buf, w, h, framebuf.MONO_VLSB)
        self._khoi_tao()
        self.clear()
        self.blit()

    # ---------- giao thuc thap ----------
    def _cmd(self, cmd):
        self.i2c.writeto(self.addr, bytes([0x00, cmd]))

    def _data(self, du_lieu):
        # gui tung doan nho de khong vuot FIFO I2C
        for i in range(0, len(du_lieu), 64):
            self.i2c.writeto(self.addr, b"\x40" + du_lieu[i:i + 64])

    def _khoi_tao(self):
        la_64 = self.h >= 64
        for cmd in (
            0xAE,          # tat man hinh khi cau hinh
            0xD5, 0x80,    # tan so xung nhip
            0xA8, self.h - 1,   # he so quet dong (multiplex)
            0xD3, 0x00,    # lech hang hien thi (offset) = 0
            0x40,          # dong bat dau = 0
            0x8D, 0x14,    # bat bom tang ap trong module
            0x20, 0x00,    # che do bo nho: ghi tuan tu ngang
            0xA1,          # chieu quet cot
            0xC8,          # chieu quet hang
            0xDA, 0x12 if la_64 else 0x02,   # cau hinh chan COM
            0x81, 0xCF,    # do tuong phan
            0xD9, 0xF1,    # chu ky tien nat
            0xDB, 0x40,    # muc ap VCOM
            0xA4,          # hien thi theo noi dung RAM
            0xA6,          # hien thi khong am ban
            0xAF,          # bat man hinh
        ):
            self._cmd(cmd)
        time.sleep_ms(50)

    # ---------- ve ----------
    def clear(self, color=0):
        self.fb.fill(0 if not color else 0xFF)

    def text(self, chuoi, x, y, color=1):
        """Ve 1 dong chu ASCII 8x8 (nen bo dau truoc khi goi)."""
        self.fb.text(str(chuoi), x, y, 1 if color else 0)

    def show_lines(self, lines, color=1, bg=0, x=0, y_start=10, line_h=11,
                   title=None):
        """Xoa man hinh, ve tieu de + danh sach dong (toi da w//8 ky tu/dong),
        sau do blit len OLED. Neu so dong nhieu hon khoang giua cho phep, tu
        nen khoang cach dong (toi thieu 8 px) de moi dong deu hien du man hinh."""
        self.clear(bg)
        if title is not None:
            self.fb.text(str(title)[:self.w // 8], x, 0, 1)
        if lines:
            line_h = min(line_h, max(8, (self.h - y_start) // len(lines)))
        y = y_start
        for dong in lines:
            if y > self.h - 8:
                break
            self.fb.text(str(dong)[:self.w // 8], x, y, 1)
            y += line_h
        self.blit()

    def blit(self):
        """Gui toan bo framebuffer ra OLED.
        v1.2: ve theo che do TRANG (page addressing) cho CA HAI loai chip —
        SSD1306 va SH1106 deu hien dung dung. Ban cu (v1.1) ve che do ngang
        0x21/0x22 chi dung voi SSD1306; man SH1106 khong hieu lenh nay nen
        hien chu nhiem/chen lap. SH1106 co RAM 132 cot nen le cot dau = 2 de
        chu dung vi tri; SSD1306 le 0. Dat sai loai chip van doc duoc chu,
        chi le 2 px."""
        self._cmd(0x20)          # chon che do ghi theo trang
        self._cmd(0x02)          # (SH1106 khong ho tro lenh nay -> tu bo qua)
        lech = 2 if self.chip == "sh1106" else 0
        for trang in range(self.pages):
            self._cmd(0xB0 | trang)              # chon trang (8 dong pixel)
            self._cmd(0x00 | (lech & 0x0F))      # cot: nibble thap
            self._cmd(0x10 | (lech >> 4))        # cot: nibble cao
            self._data(self.buf[trang * self.w:(trang + 1) * self.w])

    def contrast(self, muc):
        """muc: 0..255 — chinh do tuong phan (man OLED khong co backlight)."""
        self._cmd(0x81)
        self._cmd(max(0, min(255, int(muc))))