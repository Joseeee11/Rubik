import serial
import time
import threading
import numpy as np
import cv2
import pyttsx3

# ==========================================
# CONFIGURACIÓN
# ==========================================
NUM_MOTORES = 16
HEADER = b'\xAA\x55'
BAUDRATE = 921600
PUERTO = "COM11"  # <-- Ajusta tu puerto aquí

# Índices de los motores (Ojos y Párpados)
M_OJO_IZQ_V = 0
M_OJO_IZQ_H = 1
M_PARP_IZQ_SUP = 2
M_PARP_IZQ_INF = 3
M_OJO_DER_V = 4
M_OJO_DER_H = 5
M_PARP_DER_SUP = 6
M_PARP_DER_INF = 7

# Índices de los motores (Expresiones Faciales)
M_CEJA_IZQ = 8
M_FRENTE_NARIZ_IZQ = 9
M_MEJILLA_IZQ = 10
M_LABIO_SUP = 11
M_CEJA_DER = 12
M_FRENTE_NARIZ_DER = 13
M_MEJILLA_DER = 14
M_MANDIBULA = 15

# ==========================================
# COLORES POR EMOCIÓN (BGR para OpenCV)
# ==========================================
COLORES_EMOCIONES = {
    "NORMAL":      (200, 200, 200),  # gris claro
    "FELIZ":       (0,   220, 100),  # verde
    "TRISTE":      (200, 100, 0),    # azul oscuro
    "ENOJADO":     (0,   0,   220),  # rojo
    "ASOMBRO":     (0,   200, 255),  # amarillo/dorado
    "ASCO":        (0,   140, 100),  # verde oscuro
    "MISTERIOSO":  (180, 50,  180),  # púrpura
    "CURIOSO":     (220, 180, 0),    # cian/turquesa
    "PARPADEO":    (150, 150, 150),  # gris
    "MANDÍBULA":   (100, 180, 255),  # naranja claro
}

EMOJIS_EMOCIONES = {
    "NORMAL":      "😐",
    "FELIZ":       "😄",
    "TRISTE":      "😢",
    "ENOJADO":     "😠",
    "ASOMBRO":     "😲",
    "ASCO":        "🤢",
    "MISTERIOSO":  "🕵️",
    "CURIOSO":     "🤔",
    "PARPADEO":    "😑",
    "MANDÍBULA":   "👄",
}

# ==========================================
# TTS — Motor de voz (pyttsx3)
# ==========================================
_engine = None
_tts_lock = threading.Lock()

def _inicializar_tts():
    """Inicializa el motor TTS una sola vez."""
    global _engine
    if _engine is not None:
        return
    _engine = pyttsx3.init()
    _engine.setProperty("rate", 180)   # velocidad moderada
    _engine.setProperty("volume", 1.0)
    # Intentar seleccionar voz en español
    for v in _engine.getProperty("voices"):
        if "es" in v.id.lower() or "spanish" in v.name.lower():
            _engine.setProperty("voice", v.id)
            print(f"🔊 Voz TTS: {v.name}")
            break
    else:
        print("🔊 TTS: usando voz por defecto (no se encontró español)")

def decir(texto: str):
    """Dice el texto en voz alta en un hilo separado para no bloquear."""
    def _hablar():
        with _tts_lock:
            _engine.say(texto)
            _engine.runAndWait()
    hilo = threading.Thread(target=_hablar, daemon=True)
    hilo.start()
    return hilo

# ==========================================
# VENTANA DE VISUALIZACIÓN (OpenCV)
# ==========================================
ANCHO_VENTANA = 800
ALTO_VENTANA = 500
NOMBRE_VENTANA = "Zoe - Testing Expresiones"

_historial_expresiones: list[tuple[str, float]] = []
_MAX_HISTORIAL = 8

def mostrar_expresion(nombre: str, detalle: str = ""):
    """
    Muestra la expresión actual en una ventana OpenCV con:
    - Nombre grande de la emoción
    - Color de fondo según la emoción
    - Detalle de los motores
    - Historial de las últimas expresiones
    """
    _historial_expresiones.append((nombre, time.time()))
    if len(_historial_expresiones) > _MAX_HISTORIAL:
        _historial_expresiones.pop(0)

    # Crear imagen
    color_bg = COLORES_EMOCIONES.get(nombre, (100, 100, 100))
    # Fondo con color suave (mezcla con negro)
    bg_suave = tuple(int(c * 0.3) for c in color_bg)
    img = np.full((ALTO_VENTANA, ANCHO_VENTANA, 3), bg_suave, dtype=np.uint8)

    # Barra superior con color de la emoción
    cv2.rectangle(img, (0, 0), (ANCHO_VENTANA, 100), color_bg, -1)

    # Título: nombre de la emoción
    emoji = EMOJIS_EMOCIONES.get(nombre, "")
    titulo = f"{nombre}"
    # Calcular tamaño del texto para centrarlo
    (tw, th), _ = cv2.getTextSize(titulo, cv2.FONT_HERSHEY_DUPLEX, 2.0, 3)
    x_titulo = (ANCHO_VENTANA - tw) // 2
    cv2.putText(img, titulo, (x_titulo, 70),
                cv2.FONT_HERSHEY_DUPLEX, 2.0, (255, 255, 255), 3, cv2.LINE_AA)

    # Subtítulo con detalle de motores
    if detalle:
        lineas = detalle.split("\n")
        y_base = 140
        for i, linea in enumerate(lineas):
            cv2.putText(img, linea, (30, y_base + i * 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1, cv2.LINE_AA)

    # Historial en la parte inferior
    y_hist = ALTO_VENTANA - 30
    cv2.putText(img, "Historial:", (20, y_hist - len(_historial_expresiones) * 25 - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1, cv2.LINE_AA)
    for i, (expr, t) in enumerate(reversed(_historial_expresiones)):
        color_h = COLORES_EMOCIONES.get(expr, (150, 150, 150))
        y = y_hist - i * 25
        cv2.circle(img, (30, y - 5), 6, color_h, -1)
        cv2.putText(img, expr, (45, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1, cv2.LINE_AA)

    # Instrucciones
    cv2.putText(img, "Presiona ESC en esta ventana para salir",
                (ANCHO_VENTANA - 380, ALTO_VENTANA - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (120, 120, 120), 1, cv2.LINE_AA)

    cv2.imshow(NOMBRE_VENTANA, img)
    cv2.waitKey(1)  # Refrescar sin bloquear


def esperar_con_ventana(duracion: float) -> bool:
    """
    Espera 'duracion' segundos mientras mantiene viva la ventana OpenCV.
    Devuelve False si el usuario presionó ESC (señal de salida).
    """
    t_fin = time.time() + duracion
    while time.time() < t_fin:
        key = cv2.waitKey(50) & 0xFF
        if key == 27:  # ESC
            return False
    return True


# ==========================================
# FUNCIONES DEL ROBOT
# ==========================================

def enviar_angulos(puerto_serial, estado_motores):
    """Envía el array de 16 ángulos al ESP32."""
    payload = HEADER + bytes(estado_motores)
    puerto_serial.write(payload)

def aplicar_mirada(estado, hori=90, vert=90, parp_sup=90, parp_inf=90):
    """Ajusta la dirección de los ojos y la apertura de los párpados."""
    estado[M_OJO_IZQ_H] = hori
    estado[M_OJO_DER_H] = hori
    estado[M_OJO_IZQ_V] = vert
    estado[M_OJO_DER_V] = vert
    
    estado[M_PARP_IZQ_SUP] = parp_sup
    estado[M_PARP_DER_SUP] = parp_sup
    estado[M_PARP_IZQ_INF] = parp_inf
    estado[M_PARP_DER_INF] = parp_inf

def aplicar_expresion(estado, ceja_i=90, ceja_d=90, nariz_i=90, nariz_d=90, mej_i=90, mej_d=90, labio=90, mandibula=0):
    """Ajusta los motores de la cara para crear gestos."""
    estado[M_CEJA_IZQ] = ceja_i
    estado[M_CEJA_DER] = ceja_d
    estado[M_FRENTE_NARIZ_IZQ] = nariz_i
    estado[M_FRENTE_NARIZ_DER] = nariz_d
    estado[M_MEJILLA_IZQ] = mej_i
    estado[M_MEJILLA_DER] = mej_d
    estado[M_LABIO_SUP] = labio
    estado[M_MANDIBULA] = mandibula

def centrar_todo(estado):
    """Devuelve todos los motores de la cara a su posición de descanso (90°)."""
    for i in range(NUM_MOTORES):
        estado[i] = 90
    estado[M_MANDIBULA] = 0


def formatear_motores(estado):
    """Devuelve un string legible con el estado de los motores de expresión."""
    nombres = {
        M_CEJA_IZQ: "Ceja Izq", M_CEJA_DER: "Ceja Der",
        M_FRENTE_NARIZ_IZQ: "Nariz Izq", M_FRENTE_NARIZ_DER: "Nariz Der",
        M_MEJILLA_IZQ: "Mejilla Izq", M_MEJILLA_DER: "Mejilla Der",
        M_LABIO_SUP: "Labio Sup", M_MANDIBULA: "Mandibula",
        M_PARP_IZQ_SUP: "Parp Izq Sup", M_PARP_DER_SUP: "Parp Der Sup",
        M_PARP_IZQ_INF: "Parp Izq Inf", M_PARP_DER_INF: "Parp Der Inf",
        M_OJO_IZQ_H: "Ojo Izq H", M_OJO_DER_H: "Ojo Der H",
        M_OJO_IZQ_V: "Ojo Izq V", M_OJO_DER_V: "Ojo Der V",
    }
    lineas = []
    # Fila 1: expresiones faciales
    expr_ids = [M_CEJA_IZQ, M_CEJA_DER, M_FRENTE_NARIZ_IZQ, M_FRENTE_NARIZ_DER,
                M_MEJILLA_IZQ, M_MEJILLA_DER, M_LABIO_SUP, M_MANDIBULA]
    linea1 = "  ".join(f"{nombres[m]}={estado[m]}" for m in expr_ids)
    lineas.append(linea1)
    # Fila 2: ojos y párpados
    ojos_ids = [M_PARP_IZQ_SUP, M_PARP_DER_SUP, M_PARP_IZQ_INF, M_PARP_DER_INF]
    linea2 = "  ".join(f"{nombres[m]}={estado[m]}" for m in ojos_ids)
    lineas.append(linea2)
    return "\n".join(lineas)


# ==========================================
# RUTINAS DE EXPRESIONES
# ==========================================

def ejecutar_expresion(ser, estado, nombre, texto_voz, configurar_fn):
    """
    Aplica una expresión, la muestra en pantalla, la dice en voz alta
    y espera mostrando la ventana.

    Args:
        ser: Puerto serial.
        estado: Lista de ángulos de motores.
        nombre: Nombre de la expresión para mostrar.
        texto_voz: Texto que dirá pyttsx3 en voz alta.
        configurar_fn: Función lambda/callable que configura los motores.
    Returns:
        False si el usuario quiere salir (ESC), True si debe continuar.
    """
    print(f"\n{'='*50}")
    print(f"  {EMOJIS_EMOCIONES.get(nombre, '')} Expresión: {nombre}")
    print(f"{'='*50}")

    configurar_fn()
    enviar_angulos(ser, estado)

    detalle = formatear_motores(estado)
    print(f"  Motores: {detalle}")

    # Mostrar en ventana y decir en voz alta al mismo tiempo
    mostrar_expresion(nombre, detalle)
    hilo_voz = decir(texto_voz)

    # Esperar 3 segundos manteniendo la ventana viva
    if not esperar_con_ventana(3.0):
        return False

    return True


def main():
    print(f"🤖 Conectando a Zoé en {PUERTO}...")
    
    try:
        ser = serial.Serial(PUERTO, BAUDRATE, timeout=1)
        time.sleep(2)  # Esperar a que el ESP32 reinicie
        ser.reset_input_buffer()
        print("✅ ¡Conexión exitosa!")

        # Inicializar TTS
        _inicializar_tts()

        # Crear ventana
        cv2.namedWindow(NOMBRE_VENTANA, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(NOMBRE_VENTANA, ANCHO_VENTANA, ALTO_VENTANA)

        print("\n🎭 Iniciando rutina de prueba de emociones...")
        print("   Presiona ESC en la ventana para salir\n")
        
        estado = [90] * NUM_MOTORES
        continuar = True

        while continuar:

            # ── 0. PRUEBA DE MANDÍBULA ──
            print("\n👄 INICIANDO PRUEBA DE MANDÍBULA (0 a 180)...")
            centrar_todo(estado)
            enviar_angulos(ser, estado)
            mostrar_expresion("MANDÍBULA", "Preparando prueba de mandibula...")
            decir("Iniciando prueba de mandíbula")
            if not esperar_con_ventana(2.0):
                break

            for angulo in [0, 45, 90, 135, 180]:
                print(f"   -> Moviendo mandíbula a: {angulo}°")
                estado[M_MANDIBULA] = angulo
                enviar_angulos(ser, estado)
                mostrar_expresion("MANDÍBULA", f"Angulo de mandibula: {angulo} grados")
                decir(f"Mandíbula a {angulo} grados")
                if not esperar_con_ventana(1.5):
                    continuar = False
                    break
            
            if not continuar:
                break

            print("   -> Cerrando mandíbula...")
            estado[M_MANDIBULA] = 0
            enviar_angulos(ser, estado)
            mostrar_expresion("MANDÍBULA", "Cerrando mandibula: 0 grados")
            if not esperar_con_ventana(2.0):
                break

            # ── 1. NORMAL ──
            continuar = ejecutar_expresion(
                ser, estado, "NORMAL",
                "Expresión normal. Todos los motores en posición de descanso.",
                lambda: (centrar_todo(estado),)
            )
            if not continuar:
                break
            
            # ── 2. FELIZ ──
            continuar = ejecutar_expresion(
                ser, estado, "FELIZ",
                "Expresión feliz. Mejillas arriba, cejas levantadas, labio arriba.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=135, ceja_d=135, mej_i=180, mej_d=180, labio=180),
                    aplicar_mirada(estado, parp_sup=90, parp_inf=135),
                )
            )
            if not continuar:
                break

            # ── 3. TRISTE ──
            continuar = ejecutar_expresion(
                ser, estado, "TRISTE",
                "Expresión triste. Mejillas abajo, labio abajo, cejas caídas, mirada baja.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=45, ceja_d=45, mej_i=0, mej_d=0, labio=0),
                    aplicar_mirada(estado, parp_sup=45, parp_inf=90, vert=45),
                )
            )
            if not continuar:
                break

            # ── 4. ENOJADO ──
            continuar = ejecutar_expresion(
                ser, estado, "ENOJADO",
                "Expresión enojada. Cejas fruncidas, nariz arrugada, mandíbula abierta.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=0, ceja_d=0, nariz_i=0, nariz_d=0, mej_i=90, mej_d=90, labio=180, mandibula=120),
                    aplicar_mirada(estado, parp_sup=45, parp_inf=135),
                )
            )
            
            if not continuar:
                break

            # ── 5. ASOMBRO ──
            continuar = ejecutar_expresion(
                ser, estado, "ASOMBRO",
                "Expresión de asombro. Cejas muy levantadas, ojos bien abiertos, mandibula abierta.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=180, ceja_d=180, nariz_i=180, nariz_d=180, mej_i=90, mej_d=90, labio=90, mandibula=150),
                    aplicar_mirada(estado, parp_sup=180, parp_inf=90),
                )
            )
            if not continuar:
                break

            # ── 6. ASCO ──
            continuar = ejecutar_expresion(
                ser, estado, "ASCO",
                "Expresión de asco. Nariz muy arrugada, labio subido, ojos achinados.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=0, ceja_d=0, nariz_i=0, nariz_d=0, mej_i=135, mej_d=135, labio=180, mandibula=120),
                    aplicar_mirada(estado, parp_sup=60, parp_inf=150),
                )
            )
            if not continuar:
                break
            
            # ── 7. MISTERIOSO ──
            continuar = ejecutar_expresion(
                ser, estado, "MISTERIOSO",
                "Expresión misteriosa. Ceja izquierda levantada, ceja derecha fruncida, mirada de reojo.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=180, ceja_d=0, nariz_i=90, nariz_d=90, mej_i=90, mej_d=90, labio=90, mandibula=0),
                    aplicar_mirada(estado, hori=0, parp_sup=60, parp_inf=120),
                )
            )
            if not continuar:
                break

            # ── 8. CURIOSO ──
            continuar = ejecutar_expresion(
                ser, estado, "CURIOSO",
                "Expresión curiosa. Cejas muy levantadas, ojos bien abiertos, mirada hacia arriba.",
                lambda: (
                    aplicar_expresion(estado, ceja_i=180, ceja_d=180, nariz_i=180, nariz_d=180, mej_i=90, mej_d=90, labio=90, mandibula=0),
                    aplicar_mirada(estado, vert=140, parp_sup=180, parp_inf=90),
                )
            )
            if not continuar:
                break

            # ── 9. PARPADEO ──
            print("\n😑 Parpadeando...")
            mostrar_expresion("PARPADEO", "Cerrando parpados superiores...")
            decir("Parpadeando")
            centrar_todo(estado)
            estado[M_PARP_IZQ_SUP] = 0
            estado[M_PARP_DER_SUP] = 0
            enviar_angulos(ser, estado)
            if not esperar_con_ventana(0.3):
                break
            
            # Abrir párpados
            estado[M_PARP_IZQ_SUP] = 90
            estado[M_PARP_DER_SUP] = 90
            enviar_angulos(ser, estado)
            mostrar_expresion("PARPADEO", "Abriendo parpados...")
            if not esperar_con_ventana(1.0):
                break

            # ── REPETIR CURIOSO + PARPADEO (2 veces más como en el original) ──
            for rep in range(2):
                continuar = ejecutar_expresion(
                    ser, estado, "CURIOSO",
                    "Curioso de nuevo.",
                    lambda: (
                        aplicar_expresion(estado, ceja_i=180, ceja_d=180, nariz_i=180, nariz_d=180, mej_i=90, mej_d=90, labio=90, mandibula=0),
                        aplicar_mirada(estado, vert=140, parp_sup=180, parp_inf=90),
                    )
                )
                if not continuar:
                    break

                # Parpadeo
                centrar_todo(estado)
                estado[M_PARP_IZQ_SUP] = 0
                estado[M_PARP_DER_SUP] = 0
                enviar_angulos(ser, estado)
                mostrar_expresion("PARPADEO", "Parpadeando...")
                if not esperar_con_ventana(0.3):
                    continuar = False
                    break
                estado[M_PARP_IZQ_SUP] = 90
                estado[M_PARP_DER_SUP] = 90
                enviar_angulos(ser, estado)
                if not esperar_con_ventana(1.0):
                    continuar = False
                    break

            if not continuar:
                break

            # Pausa final antes de repetir el ciclo
            mostrar_expresion("NORMAL", "Fin del ciclo. Reiniciando en 3 segundos...")
            centrar_todo(estado)
            enviar_angulos(ser, estado)
            decir("Fin del ciclo. Reiniciando.")
            if not esperar_con_ventana(3.0):
                break

    except serial.SerialException as e:
        print(f"\n❌ Error de puerto serial: {e}")
    except KeyboardInterrupt:
        pass
    finally:
        print("\n\n⏹️ Prueba detenida. Centrando motores...")
        try:
            centrar_todo(estado)
            enviar_angulos(ser, estado)
        except Exception:
            pass
        if 'ser' in locals() and ser.is_open:
            ser.close()
        cv2.destroyAllWindows()
        print("✅ Zoé descansando. ¡Hasta luego!")

if __name__ == "__main__":
    main()
