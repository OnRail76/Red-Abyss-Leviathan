# Reconstrucción de la V1.0

Este directorio contiene la base binaria RC2, mapas compactos, generadores de parches RC3/RC4 y corrección de intermisiones. No es el fuente ensamblador íntegro del motor original. Los archivos de audio contienen datos originales del AY y sus generadores.

Desde este directorio, con Python 3, NumPy y Pillow:

```sh
python3 abyss_rc3/build_rc3.py --base base/RC2_BASE.tap --maps mapas --out abyss_rc3/RED_ABYSS_LEVIATHAN_RC3_MULTICARGA.tap
python3 abyss_rc4/build_rc4.py
python3 abyss_rc4_fix/centrar_intermisiones.py abyss_rc4/RED_ABYSS_LEVIATHAN_RC4_MULTICARGA.tap ../juego/RED_ABYSS_LEVIATHAN_V1.0.tap
```

Los registros de pruebas Z80 incluyen carga simulada. La prueba jugable definitiva fue realizada por el autor.
