# ==========================================================
# SMART SOIL ADVISOR — DRIVER MAN HINH ST7789 (toi gian)
# MicroPython — ESP32-S3 Combo
# ----------------------------------------------------------
# Driver ST7789toi gian qua SPI + framebuf, dung cho man hinh
# 240x240 (hoac 135x240 — dat w/h trong cau hinh).
# Font 8x8 ASCII cua MicroPython: khong hien thi duoc dau tieng Viet,
# firmware chinh da tu bo dau truoc khi ve (ham bo_dau trong main.py).
# Neu bo khong co man hinh, dung cau hinh driver="none" trong main.py.
# ==========================================================

from machine import Pin, SPI, PWM
import framebuf
import time

# Lenh ST7789
SWRESET = const(0x01)
SLPOUT = const(0x11)
NORON = const(0x13)
INVOFF = const(0x20)
INVON = const(0x21)
DISPOFF = const(0x28)
DISPON = const(0x29)
CASET = const(0x2A)
RASET = const(0x2B)
RAMWR = const(0x2C)
COLMOD = const(0x3A)
MADCTL = const(0x36)


def color565(r, g, b):
    """Doi RGB888 -> RGB565 (dung truc tiep cho framebuf.RGB565)."""
    return (r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3


class ST7789:
    def __init__(self, spi_id=1, sck=36, mosi=35, dc=37, rst=38, cs=39,
                 bl=None, w=240, h=240, baud=40_000_000):
        self.w = w
        self.h = h
        self.spi = SPI(spi_id, baudrate=baud, polarity=1, phase=1,
                       sck=Pin(sck), mosi=Pin(mosi))
        self.dc = Pin(dc, Pin.OUT)
        self.rst = Pin(rst, Pin.OUT) if rst is not None else None
        self.cs = Pin(cs, Pin.OUT, value=1)
        self.bl = PWM(Pin(bl, Pin.OUT), freq=1000, duty_u16=32768) if bl is not None else None

        self.buf = bytearray(w * h * 2)          # buffer nen de doc/hoan doi byte
        self.fb = framebuf.FrameBuffer(self.buf, w, h, framebuf.RGB565)
        self._init_lcd()

    # ---------- giao thuc thap ----------
    def _write_cmd(self, cmd):
        self.cs(0)
        self.dc(0)
        self.spi.write(bytearray([cmd]))
        self.cs(1)

    def _write_data(self, data):
        self.cs(0)
        self.dc(1)
        self.spi.write(data)
        self.cs(1)

    def _init_lcd(self):
        self.cs(1)
        self.dc(0)
        if self.rst is not None:
            self.rst(1)
            time.sleep_ms(10)
            self.rst(0)
            time.sleep_ms(10)
            self.rst(1)
            time.sleep_ms(120)
        self._write_cmd(SWRESET)
        time.sleep_ms(150)
        self._write_cmd(SLPOUT)
        time.sleep_ms(120)
        self._write_cmd(COLMOD)
        self._write_data(b"\x55")          # 16 bit/px
        self._write_cmd(MADCTL)
        self._write_data(b"\x00")          # xoay ngang mac dinh (sua neu man hinh lat)
        self._write_cmd(INVON)             # man ST7789 thuong can inversion on
        self._write_cmd(NORON)
        self._write_cmd(DISPON)
        time.sleep_ms(50)
        self.clear()

    # ---------- ve ----------
    def clear(self, color=0x0000):
        self.fb.fill(color)

    def text(self, chuoi, x, y, color=color565(255, 255, 255)):
        """Ve 1 dong chu ASCII 8x8 (nen bo dau truoc khi goi)."""
        self.fb.text(str(chuoi), x, y, color)

    def show_lines(self, lines, color=color565(230, 230, 230),
                   bg=0x0000, x=8, y_start=8, line_h=20, title=None):
        """Xoa man hinh, ve danh sach dong, sau do blit len LCD."""
        self.clear(bg)
        y = y_start
        if title is not None:
            self.fb.text(str(title), x, y, color565(80, 220, 120))
            y += line_h + 6
        for dong in lines:
            if y > self.h - 10:
                break
            self.fb.text(str(dong)[:29], x, y, color)
            y += line_h
        self.blit()

    def blit(self):
        """Gui toan bo framebuffer ra man hinh (hoan doi byte RGB565)."""
        self._write_cmd(CASET)
        self._write_data(bytes([0, 0, 0, self.w - 1]))
        self._write_cmd(RASET)
        self._write_data(bytes([0, 0, 0, self.h - 1]))
        self._write_cmd(RAMWR)
        n = self.w * self.h * 2
        du_lieu = bytearray(n)
        du_lieu[0::2] = self.buf[1::2]   # hoan doi byte cao/thap -> big-endian cua ST7789
        du_lieu[1::2] = self.buf[0::2]
        self._write_data(du_lieu)

    def backlight(self, muc):
        """muc: 0..100 (%)"""
        if self.bl is not None:
            self.bl.duty_u16(int(muc * 65535 / 100))
