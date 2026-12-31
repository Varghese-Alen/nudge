"""Everything on the Nudge board: symbol, footprint, value, maker part number, pins and place.
Positions are the case positions of ../../docs/LAYOUT.md in mm (X right, Y up, seen from the front). Side F = front, B = back."""
import math

NAME = "nudge_board"
R4, C4 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric"
C6, C8 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
LED, SOT6 = "LED_SMD:LED_0402_1005Metric", "Package_TO_SOT_SMD:SOT-23-6"
WHITE = "XINGLIGHT XL-1005UWC"
DIAL = (0., 14.6)
HEAT = (6., 4., 16., 17.)                                    # ground copper that cools the charger: the router avoids cutting it
RING = 10.4
CHIP = (11.975, 8.407)                                       # middle of the charger; puts its pins on the router's grid


def near(u, v, turn):
    """a place on the back, seen from the front, counted from (12, 8.4) at the charger"""
    return (round(12 + u, 3), round(8.4 + v, 3), turn, "B")


# Drawn copper around the charger on the back, as in TI SLUSFA4C chapter 11: (net, corners counted from (12, 8.4)).
# The loop PMID, capacitor, ground is as small as it gets, SW leaves between the pads of the two PMID capacitors.
COPPER = [
    ("BSW", [(-.3, 1.2), (-.1, 1.2), (-.05, 1.6), (-.05, 5.2), (.42, 5.4), (.42, 6.4), (1.3, 6.4), (1.3, 6.8), (.42, 6.8), (.42, 7.3), (-.8, 7.3), (-.8, 5.4), (-.35, 5.2), (-.35, 1.6)]),
    ("PMID", [(.1, 1.2), (.3, 1.2), (.36, 1.6), (.36, 2.06), (1.15, 2.06), (1.15, 4.6), (.11, 4.6), (.11, 1.6)]),
    ("VBUS", [(.5, 1.2), (.7, 1.2), (.7, 1.6), (2.2, 1.6), (2.2, 3.6), (1.5, 3.6), (1.5, 1.9), (.5, 1.9)]),
    ("REGN", [(1.2, .3), (2.1, .3), (2.3, -.3), (3.1, -.3), (3.1, .6), (2.3, .6), (2.2, .5), (1.2, .5)]),
    ("SYS", [(-4.4, 7.3), (-1.75, 7.3), (-1.75, 5.2), (-3.2, 5.), (-3.2, -1.6), (-.7, -1.6), (-.7, -1.2), (-.5, -1.2), (-.5, -3.), (-4.4, -3.)]),
    ("VBAT", [(-.3, -1.2), (-.1, -1.2), (-.1, -1.6), (.02, -1.95), (1.4, -1.95), (1.4, -2.95), (-.33, -2.95), (-.33, -1.6)]),
    ("GND", [(-.7, 1.2), (-.5, 1.2), (-.5, 4.6), (-1.5, 4.6), (-1.5, 2.06), (-.76, 2.06), (-.76, 1.6), (-.7, 1.5)]),    # only kept free, the ground area fills it
]
COPPER = [(n, [(round(12 + u, 3), round(8.4 + v, 3)) for u, v in p]) for n, p in COPPER]

# Twelve lights on four wires. The order around the dial is a closed walk that uses every pair of wires once in each
# direction, so neighbours always share a wire: light i goes from WALK[i] (anode) to WALK[i + 1] (cathode).
WALK = "123424143132"

U1 = {"1": "GND", "2": "GND", "15": "GND", "33": "GND", "55": "GND", "28": "VDD", "30": "SYS", "32": "VBUS", "34": "USB_D-", "35": "USB_D+",
      "17": "XL1", "18": "XL2", "19": "SCREEN_ON", "20": "SCLK", "21": "SI", "22": "SCS", "23": "EXTCOMIN", "24": "DISP",
      "25": "SDA", "26": "SCL", "27": "DIAL_INT", "29": "CHG_ON", "41": "CHG_INT", "16": "FRONT",
      "36": "RING1", "37": "RING2", "38": "RING3", "39": "RING4", "40": "RESET", "51": "SWDIO", "53": "SWDCLK"}

# reference: (library, symbol, value, footprint, maker part, schematic x, schematic y, {pin: net}, (X, Y, turn, side))
PARTS = {
    "U1": ("RF_Module", "MDBT50Q-1MV2", "MDBT50Q-1MV2", "RF_Module:Raytac_MDBT50Q", "Raytac MDBT50Q-1MV2", 200.66, 91.44, U1, (-12.65, 17., 270, "B")),
    "U2": ("Sensor_Magnetic", "TMAG5273x1QDBV", "TMAG5273A1", SOT6, "Texas Instruments TMAG5273A1QDBVR", 340.36, 50.8,
           {"1": "SCL", "2": "GND", "3": "GND", "4": "VDD", "5": "DIAL_INT", "6": "SDA"}, (.12, 15., 0, "F")),
    "U3": ("nudge", "BQ25628E", "BQ25628E", "nudge:TI_RYK_WQFN-18_2.5x3mm", "Texas Instruments BQ25628ERYKR", 116.84, 76.2,
           {"1": "BTST", "2": "REGN", "3": "NC", "4": "ILIM", "5": "TS_BIAS", "6": "NTC", "7": "NC", "8": "VBAT", "9": "SYS", "10": "NC", "11": "CHG_INT", "12": "SDA", "13": "SCL", "14": "CE", "15": "GND", "16": "BSW", "17": "PMID", "18": "VBUS"}, (*CHIP, 180, "B")),
    "U4": ("nudge", "TPS22917", "TPS22917", SOT6, "Texas Instruments TPS22917DBVR", 71.12, 236.22,
           {"1": "SYS", "2": "GND", "3": "SCREEN_ON", "4": "SOFT", "5": "VSCREEN", "6": "VSCREEN"}, (17.3, 34., 0, "F")),
    "U5": ("Regulator_Switching", "TPS61222DCK", "TPS61222", "Package_TO_SOT_SMD:SOT-363_SC-70-6", "Texas Instruments TPS61222DCKR", 152.4, 236.22,
           {"1": "VSCREEN", "2": "5V", "3": "GND", "4": "5V", "5": "SW", "6": "VSCREEN"}, (17.3, 42.2, 0, "F")),
    "U6": ("Power_Protection", "USBLC6-2SC6", "USBLC6-2SC6", SOT6, "STMicroelectronics USBLC6-2SC6", 58.42, 127.,
           {"1": "USB_D-", "2": "GND", "3": "USB_D+", "4": "USB_D+", "5": "VBUS", "6": "USB_D-"}, (12.05, 18., 0, "F")),
    "Q1": ("Transistor_FET", "BSS138", "BSS138", "Package_TO_SOT_SMD:SOT-23", "onsemi BSS138", 335.28, 236.22, {"1": "FRONT", "2": "GND", "3": "FRONT_K"}, (-6., 27.6, 0, "F")),
    "Y1": ("Device", "Crystal", "32.768 kHz", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "Epson Q13FC13500004", 254., 43.18, {"1": "XL1", "2": "XL2"}, (-1., 21.4, 90, "B")),
    "L1": ("Device", "L", "4.7 uH", "Inductor_SMD:L_1008_2520Metric", "Murata DFE252012F-4R7M=P2", 121.92, 218.44, {"1": "VSCREEN", "2": "SW"}, (17.3, 39., 0, "F")),
    "J1": ("Connector", "USB_C_Receptacle_USB2.0_16P", "USB4720-03-A", "nudge:GCT_USB4720-03-A", "GCT USB4720-03-A", 33.02, 71.12,
           dict(A1="GND", A12="GND", B1="GND", B12="GND", SH="GND", A4="VBUS", A9="VBUS", B4="VBUS", B9="VBUS", A5="CC1", B5="CC2", A6="USB_D+", B6="USB_D+", A7="USB_D-", B7="USB_D-", A8="NC", B8="NC"),
           (15.82, 18., 90, "F")),
    "J2": ("Connector_Generic", "Conn_01x10", "AYF531035", "nudge:Panasonic_AYF531035", "Panasonic AYF531035", 233.68, 231.14,
           {str(i + 1): n for i, n in enumerate("SCLK SI SCS EXTCOMIN DISP 5V 5V EXTMODE GND GND".split())}, (15.5, 57.8, 90, "F")),
    "J3": ("Connector_Generic", "Conn_01x03", "Battery wires", "nudge:Battery_3_wires", "", 160.02, 45.72, {"1": "VBAT", "2": "NTC", "3": "GND"}, (4., 28.2, 0, "F")),
    "R1": ("Device", "R", "5.1k", R4, "Yageo RC0402FR-075K1L", 63.5, 58.42, {"1": "CC1", "2": "GND"}, (13.2, 13.4, 0, "F")),
    "R2": ("Device", "R", "5.1k", R4, "Yageo RC0402FR-075K1L", 76.2, 58.42, {"1": "CC2", "2": "GND"}, (13.2, 22.6, 0, "F")),
    **{f"R{5 + i}": ("Device", "R", "100", R4, "Yageo RC0402FR-07100RL", 274.32 + 12.7 * i, 154.94, {"1": f"RING{i + 1}", "2": f"L{i + 1}"}, (-7.9 - 1.5 * i, 9.6, 270, "B")) for i in range(4)},
    "R9": ("Device", "R", "10k", R4, "Yageo RC0402FR-0710KL", 299.72, 45.72, {"1": "VDD", "2": "SDA"}, (-.8, 17.6, 90, "B")),
    "R10": ("Device", "R", "10k", R4, "Yageo RC0402FR-0710KL", 312.42, 45.72, {"1": "VDD", "2": "SCL"}, (.5, 17.6, 90, "B")),
    "R11": ("Device", "R", "150", R4, "Yageo RC0402FR-07150RL", 284.48, 241.3, {"1": "F1", "2": "FRONT_K"}, (-11., 26.15, 0, "F")),
    "R12": ("Device", "R", "150", R4, "Yageo RC0402FR-07150RL", 297.18, 241.3, {"1": "F2", "2": "FRONT_K"}, (-4.7, 25.4, 180, "F")),
    "R13": ("Device", "R", "150", R4, "Yageo RC0402FR-07150RL", 309.88, 241.3, {"1": "F3", "2": "FRONT_K"}, (6., 25.7, 180, "F")),
    "R14": ("Device", "R", "0", R4, "Yageo RC0402JR-070RL", 259.08, 220.98, {"1": "EXTMODE", "2": "GND"}, (19.6, 51.8, 90, "F")),
    "R15": ("Device", "R", "0 (not fitted)", R4, "", 259.08, 246.38, {"1": "5V", "2": "EXTMODE"}, (18.2, 51.8, 270, "F")),
    "C2": ("Device", "C", "4.7uF 25V", C6, "Samsung CL10A475KA8NQNC", 243.84, 25.4, {"1": "VBUS", "2": "GND"}, (-2.85, 12.2, 0, "B")),
    "C4": ("Device", "C", "4.7uF 25V", C6, "Samsung CL10A475KA8NQNC", 226.06, 25.4, {"1": "SYS", "2": "GND"}, (-2.85, 13.8, 0, "B")),
    "C5": ("Device", "C", "4.7uF 25V", C6, "Samsung CL10A475KA8NQNC", 173.99, 25.4, {"1": "VDD", "2": "GND"}, (-2.85, 15.4, 0, "B")),
    "C6": ("Device", "C", "100nF", C4, "Samsung CL05B104KO5NNNC", 157.48, 25.4, {"1": "VDD", "2": "GND"}, (-3.4, 16.8, 0, "B")),
    "C7": ("Device", "C", "100nF", C4, "Samsung CL05B104KO5NNNC", 373.38, 45.72, {"1": "VDD", "2": "GND"}, (3., 13.4, 270, "F")),
    "C8": ("Device", "C", "20pF", C4, "Samsung CL05C200JB5NNNC", 238.76, 53.34, {"1": "XL1", "2": "GND"}, (-3.4, 22.9, 180, "B")),
    "C9": ("Device", "C", "20pF", C4, "Samsung CL05C200JB5NNNC", 269.24, 53.34, {"1": "XL2", "2": "GND"}, (1.3, 19.6, 0, "B")),
    "C10": ("Device", "C", "1nF", C4, "Samsung CL05B102KB5NNNC", 48.26, 223.52, {"1": "SYS", "2": "SOFT"}, (17.3, 31.6, 0, "F")),
    "C11": ("Device", "C", "10uF 10V", C6, "Samsung CL10A106KP8NNNC", 104.14, 243.84, {"1": "VSCREEN", "2": "GND"}, (14.6, 41.6, 270, "F")),
    "C12": ("Device", "C", "10uF 16V", C8, "Samsung CL21A106KOQNNNE", 180.34, 251.46, {"1": "5V", "2": "GND"}, (17.3, 44.9, 0, "F")),
    "C13": ("Device", "C", "1uF 25V", C4, "Murata GRM155R61E105KA12D", 198.12, 251.46, {"1": "5V", "2": "GND"}, (16.8, 51.8, 270, "F")),
    "C14": ("Device", "C", "100nF", C4, "Samsung CL05B104KO5NNNC", 215.9, 251.46, {"1": "5V", "2": "GND"}, (15.6, 51.8, 270, "F")),
    "C15": ("Device", "C", "100nF", C4, "Samsung CL05B104KO5NNNC", 165.1, 251.46, {"1": "DISP", "2": "GND"}, (14.4, 51.8, 270, "F")),
    # the charger's own parts, places seen from the middle of the chip
    "C1": ("Device", "C", "1uF 25V", C4, "Murata GRM155R61E105KA12D", 81.28, 124.46, {"1": "VBUS", "2": "GND"}, near(2.35, 2.2, 0)),
    "C16": ("Device", "C", "100nF 50V", C6, "Yageo CC0603KRX7R9BB104", 96.52, 124.46, {"1": "PMID", "2": "GND"}, near(-0.2, 2.55, 180)),
    "C17": ("Device", "C", "10uF 25V", C6, "Samsung CL10A106MA8NRNC", 111.76, 124.46, {"1": "PMID", "2": "GND"}, near(-0.2, 4.1, 180)),
    "C18": ("Device", "C", "47nF 16V", C4, "Samsung CL05B473KO5NNNC", 127.00, 124.46, {"1": "BTST", "2": "BSW"}, near(1.7, 6.6, 180)),
    "L2": ("Device", "L", "1 uH", "Inductor_SMD:L_1008_2520Metric", "Murata DFE252012F-1R0M=P2", 142.24, 124.46, {"1": "BSW", "2": "SYS"}, near(-1.275, 6.3, 180)),
    "C19": ("Device", "C", "4.7uF 25V", C6, "Samsung CL10A475KA8NQNC", 81.28, 156.21, {"1": "REGN", "2": "GND"}, near(3.5, 0.15, 0)),
    "C20": ("Device", "C", "10uF 10V", C6, "Samsung CL10A106KP8NNNC", 96.52, 156.21, {"1": "SYS", "2": "GND"}, near(-1.4, -3.3, 270)),
    "C21": ("Device", "C", "10uF 10V", C6, "Samsung CL10A106KP8NNNC", 111.76, 156.21, {"1": "SYS", "2": "GND"}, near(-2.95, -3.3, 270)),
    "C3": ("Device", "C", "10uF 10V", C6, "Samsung CL10A106KP8NNNC", 127.00, 156.21, {"1": "VBAT", "2": "GND"}, near(0.15, -3.3, 270)),
    "R3": ("Device", "R", "4.99k 1%", R4, "Yageo RC0402FR-074K99L", 142.24, 156.21, {"1": "ILIM", "2": "GND"}, near(2.9, -1.1, 0)),
    "R4": ("Device", "R", "5.23k 1%", R4, "Yageo RC0402FR-075K23L", 81.28, 187.96, {"1": "TS_BIAS", "2": "NTC"}, near(2.9, -2.4, 180)),
    "R16": ("Device", "R", "30.1k 1%", R4, "Yageo RC0402FR-0730K1L", 96.52, 187.96, {"1": "NTC", "2": "GND"}, near(2.9, -3.4, 0)),
    "R17": ("Device", "R", "100k", R4, "Yageo RC0402FR-07100KL", 111.76, 187.96, {"1": "REGN", "2": "CE"}, near(-6.4, 2.8, 0)),
    "R18": ("Device", "R", "100k", R4, "Yageo RC0402FR-07100KL", 127.00, 187.96, {"1": "CHG_ON", "2": "GND"}, near(-6.4, -2.9, 0)),
    "Q2": ("Transistor_FET", "BSS138", "BSS138", "Package_TO_SOT_SMD:SOT-23", "onsemi BSS138", 156.21, 187.96, {"1": "CHG_ON", "2": "GND", "3": "CE"}, near(-6.4, .01, 0)),
    **{f"TP{i + 1}": ("Connector", "TestPoint", n, "TestPoint:TestPoint_Pad_D1.5mm", "", 279.4 + 12.7 * i, 187.96, {"1": n}, (-13. + 2.54 * i, 6.2, 0, "B")) for i, n in enumerate(("SWDCLK", "SWDIO", "RESET", "VDD", "GND"))},
    "H1": ("Mechanical", "MountingHole", "Screw M1.6", "nudge:Screw_hole_2.0mm", "", 368.3, 187.96, {}, (-19., 5.6, 0, "F")),
    "H2": ("Mechanical", "MountingHole", "Screw M1.6", "nudge:Screw_hole_2.0mm", "", 381., 187.96, {}, (19., 5.6, 0, "F")),
}
for i in range(12):
    a = math.radians(90 - 30 * i)
    PARTS[f"D{i + 1}"] = ("Device", "LED", "white", LED, WHITE, (302.26, 353.06)[i % 2], 78.74 + 10.16 * (i // 2),
                          {"1": f"L{WALK[(i + 1) % 12]}", "2": f"L{WALK[i]}"}, (DIAL[0] + RING * math.cos(a), DIAL[1] + RING * math.sin(a), 180 - 30 * i, "F"))
for i, (x, turn) in enumerate(((-13., 180), (-2.56, 0), (7.9, 0))):
    PARTS[f"D{13 + i}"] = ("Device", "LED", "white", LED, WHITE, 297.18, 208.28 + 7.62 * i, {"1": f"F{i + 1}", "2": "SYS"}, (x, 26.15, turn, "F"))
NOT_FITTED = {"R15"}
NOT_A_PART = {"J3", "H1", "H2", "TP1", "TP2", "TP3", "TP4", "TP5"}
