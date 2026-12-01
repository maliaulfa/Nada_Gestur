"""Teori musik sederhana: tangga nada mayor dan akor."""

# kunci -> (nomor MIDI nada dasar, nama 7 nada)
KUNCI = {
    "C": (48, ["C", "D", "E", "F", "G", "A", "B"]),
    "D": (50, ["D", "E", "F#", "G", "A", "B", "C#"]),
    "E": (52, ["E", "F#", "G#", "A", "B", "C#", "D#"]),
    "F": (53, ["F", "G", "A", "Bb", "C", "D", "E"]),
    "G": (55, ["G", "A", "B", "C", "D", "E", "F#"]),
    "A": (57, ["A", "B", "C#", "D", "E", "F#", "G#"]),
}
JARAK = [0, 2, 4, 5, 7, 9, 11, 12]
JENIS = ["mayor", "minor", "minor", "mayor", "mayor", "minor", "dim", "mayor"]
ROMAWI = ["I", "II", "III", "IV", "V", "VI", "VII", "I"]
INTERVAL = {"mayor": (0, 4, 7), "minor": (0, 3, 7), "dim": (0, 3, 6)}
GAYA = {1: "Akor tahan", 2: "Arpeggio naik", 3: "Arpeggio naik-turun", 4: "Petik berirama", 5: "Melodi"}


def akor(kunci, derajat, balik=False):
    """derajat 0..7. balik=True menukar mayor <-> minor (dim menjadi mayor)."""
    dasar, nama = KUNCI[kunci]
    jenis = JENIS[derajat]
    if balik:
        jenis = "minor" if jenis == "mayor" else "mayor"
    romawi = ROMAWI[derajat] if jenis == "mayor" else ROMAWI[derajat].lower()
    if jenis == "dim":
        romawi += "°"
    if derajat == 7:
        romawi += "↑"
    akar = dasar + JARAK[derajat]
    return {
        "derajat": derajat,
        "romawi": romawi,
        "nada": nama[derajat % 7],
        "jenis": jenis,
        "midi": [akar + i for i in INTERVAL[jenis]],
    }
