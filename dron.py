import time
import traceback
import cv2
import numpy as np
from djitellopy import Tello

# =========================
# CONFIG
# =========================

DISTANCIA_TOTAL = 150
EVASION_LATERAL = 50
EVASION_AVANCE = 50

AREA_MINIMA = 1000

FRAME_WIDTH = 320
FRAME_HEIGHT = 240
CENTER_X = FRAME_WIDTH // 2

PASO = 50

# =========================
# DETECCION DE COLOR AZUL
# =========================

def detectar_obstaculo(frame):

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    lower_blue = np.array([100, 100, 50])
    upper_blue = np.array([130, 255, 255])

    mask_blue = cv2.inRange(hsv, lower_blue, upper_blue)

    kernel = np.ones((5, 5), np.uint8)

    mask_blue = cv2.morphologyEx(mask_blue, cv2.MORPH_OPEN, kernel)
    mask_blue = cv2.morphologyEx(mask_blue, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(
        mask_blue, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    if not contours:
        return None, None, mask_blue

    largest = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(largest)

    print("Area detectada:", int(area))

    if area < AREA_MINIMA:
        return None, None, mask_blue

    x, y, w, h = cv2.boundingRect(largest)
    cx = x + w // 2
    lado = "izquierda" if cx < CENTER_X else "derecha"

    cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
    cv2.putText(
        frame, "AZUL", (x, y - 10),
        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2
    )

    return "azul", lado, mask_blue

# =========================
# EVASION
# =========================

def evadir(tello, lado):

    if lado == "izquierda":
        print("Obstaculo IZQUIERDA -> esquivando DERECHA")
        tello.move_right(EVASION_LATERAL)
        tello.move_forward(EVASION_AVANCE)
        tello.move_left(EVASION_LATERAL)
    else:
        print("Obstaculo DERECHA -> esquivando IZQUIERDA")
        tello.move_left(EVASION_LATERAL)
        tello.move_forward(EVASION_AVANCE)
        tello.move_right(EVASION_LATERAL)

# =========================
# TRAYECTORIA CON DETECCION
# =========================

def volar_con_evasion(tello, frame_read, tramo_cm, etiqueta="IDA"):

    recorrido = 0

    while recorrido < tramo_cm:

        frame = frame_read.frame

        if frame is None:
            print("Frame vacio")
            avance = min(PASO, tramo_cm - recorrido)
            tello.move_forward(avance)
            recorrido += avance
            continue

        frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))

        color, lado, mask_blue = detectar_obstaculo(frame)

        cv2.imshow("Tello", frame)
        cv2.imshow("Mascara Azul", mask_blue)

        if cv2.waitKey(30) & 0xFF == ord('q'):
            break

        if color is not None:
            print(f"[{etiqueta}] Obstaculo {color.upper()} a la {lado.upper()}")
            evadir(tello, lado)
            recorrido += EVASION_AVANCE
        else:
            avance = min(PASO, tramo_cm - recorrido)
            print(f"[{etiqueta}] Avanzando {avance} cm")
            tello.move_forward(avance)
            recorrido += avance

    print(f"[{etiqueta}] Tramo completado ({recorrido} cm)")

# =========================
# MAIN
# =========================

if __name__ == "__main__":

    tello = Tello()

    try:
        tello.connect()
        tello.send_control_command("command")
        time.sleep(0.5)
        tello.send_control_command("moff")
        time.sleep(0.5)

        bateria = tello.get_battery()
        print(f"Bateria: {bateria}%")

        if bateria < 20:
            print("Bateria baja. Abortando.")
            exit()

        tello.streamon()
        frame_read = tello.get_frame_read()
        time.sleep(3)

        print("\n=== PUNTO A - Despegando ===")
        tello.takeoff()
        time.sleep(3)

        print("\n=== IDA A -> B ===")
        volar_con_evasion(tello, frame_read, DISTANCIA_TOTAL, "IDA")

        print("\n=== PUNTO B - Aterrizando ===")
        tello.land()

        print("Mision completada")

    except KeyboardInterrupt:
        print("Interrupcion manual")
        try: tello.land()
        except: pass

    except Exception:
        traceback.print_exc()
        try: tello.land()
        except: pass

    finally:
        try: tello.streamoff()
        except: pass
        cv2.destroyAllWindows()
        try: tello.end()
        except: pass
        print("Recursos liberados")
