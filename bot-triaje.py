import os
import sys
import time
import json
import requests
from dotenv import load_dotenv

# Cargar variables de entorno desde el archivo .env local
load_dotenv()

print("=== INICIANDO BOT DE TRIAJE NEXUM AI (MODO LOCAL) ===", flush=True)

# Importación del SDK oficial de Gemini
try:
    from google import genai
    from google.genai import types
    print("[OK] Librería google-genai cargada correctamente.", flush=True)
except Exception as e:
    print(f"[ERROR IMPORT]: Falló la importación de google-genai: {e}", flush=True)
    sys.exit(1)

# Variables de configuración extraídas del archivo .env
GLPI_URL = os.getenv("GLPI_URL")
APP_TOKEN = os.getenv("GLPI_APP_TOKEN")
USER_TOKEN = os.getenv("GLPI_USER_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not all([GLPI_URL, APP_TOKEN, USER_TOKEN, GEMINI_API_KEY]):
    print("[ERROR] Faltan variables en el archivo .env (GLPI_URL, GLPI_APP_TOKEN, GLPI_USER_TOKEN, GEMINI_API_KEY).", flush=True)
    sys.exit(1)

# Inicializar Cliente de Gemini
client = genai.Client(api_key=GEMINI_API_KEY)

# Mapeo de Categorías de la IA a IDs numéricos de GLPI
MAPA_CATEGORIAS = {
    "C1": 1,  # Accesos y Cuentas
    "C2": 2,  # Hardware y Equipos
    "C3": 3,  # Software y Aplicaciones
    "C4": 4,  # Redes y Telecomunicaciones
    "C5": 5,  # Seguridad Informática
    "C6": 6   # Soporte General
}

PROMPT_SISTEMA = """
Eres un especialista en ITIL para triaje automático de tickets de mesa de ayuda IT.
Analiza el título y la descripción del ticket y determina la categoría adecuada, la urgencia (1 a 4), el impacto (1 a 4) y la prioridad GLPI (1 a 5).

Categorías disponibles:
- C1: Accesos, contraseñas, permisos y cuentas de usuario.
- C2: Hardware, impresoras, portátiles, monitores y equipos físicos.
- C3: Software, programas, licencias y errores de aplicaciones.
- C4: Redes, WiFi, switches, conectividad e internet.
- C5: Seguridad informática, virus, correos sospechosos y phishing.
- C6: Consultas generales y otros requerimientos.

Escala de Urgencia e Impacto (1: Muy Baja, 2: Baja, 3: Media, 4: Alta).
Prioridad GLPI (1: Muy Baja, 2: Baja, 3: Media, 4: Alta, 5: Muy Alta).

Responde ÚNICAMENTE en formato JSON con la siguiente estructura exacta:
{
  "categoria_id": "C1",
  "urgencia_calculada": 2,
  "impacto_calculado": 2,
  "prioridad_glpi": 2
}
"""

def obtener_session_token():
    headers = {
        "App-Token": APP_TOKEN,
        "Authorization": f"user_token {USER_TOKEN}"
    }
    try:
        resp = requests.get(f"{GLPI_URL}/initSession", headers=headers, timeout=10)
        if resp.status_code == 200:
            return resp.json().get("session_token")
        else:
            print(f"[ERROR GLPI Session]: HTTP {resp.status_code} - {resp.text}", flush=True)
    except Exception as e:
        print(f"[EXCEPCIÓN Session]: {e}", flush=True)
    return None

def cerrar_session_token(session_token):
    if not session_token:
        return
    headers = {
        "App-Token": APP_TOKEN,
        "Session-Token": session_token
    }
    try:
        requests.get(f"{GLPI_URL}/killSession", headers=headers, timeout=5)
    except Exception:
        pass

def obtener_tickets_nuevos(session_token):
    headers = {
        "App-Token": APP_TOKEN,
        "Session-Token": session_token
    }
    try:
        # Consulta directa a los registros de tickets (retorna lista JSON con campos nativos)
        resp = requests.get(f"{GLPI_URL}/Ticket", headers=headers, params={"range": "0-100"}, timeout=10)
        if resp.status_code in [200, 206]:
            datos = resp.json()
            if isinstance(datos, list):
                # Filtra en Python: status 1 (Nuevo) e is_deleted 0 (No eliminado/fuera de papelera)
                return [
                    t for t in datos 
                    if isinstance(t, dict) and t.get("status") == 1 and t.get("is_deleted", 0) == 0
                ]
    except Exception as e:
        print(f"[ERROR al consultar tickets]: {e}", flush=True)
    return []

def clasificar_con_ia(titulo, descripcion, max_intentos=3):
    prompt_usuario = f"Título del ticket: {titulo}\nDescripción: {descripcion}"
    
    # Probar con modelos alternativos si uno está saturado
    modelos = ['gemini-2.0-flash', 'gemini-1.5-flash', 'gemini-3.6-flash' , 'gemini-3.5-flash', 'gemini-3.8-flash']
    
    for intento in range(1, max_intentos + 1):
        for modelo in modelos:
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt_usuario,
                    config=types.GenerateContentConfig(
                        system_instruction=PROMPT_SISTEMA,
                        response_mime_type="application/json",
                        temperature=0.2
                    )
                )
                if response and response.text:
                    return json.loads(response.text)
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str:
                    espera = intento * 5
                    print(f"[WARN Gemini 503]: Servidor con alta demanda en {modelo}. Reintentando ({intento}/{max_intentos}) en {espera}s...", flush=True)
                    time.sleep(espera)
                elif "404" in err_str:
                    # Si el modelo no existe, pasa al siguiente de la lista
                    continue
                else:
                    print(f"[Error Gemini API]: {e}", flush=True)
                    return None
    return None

def actualizar_ticket_glpi(session_token, ticket_id, clasificacion):
    headers = {
        "App-Token": APP_TOKEN,
        "Session-Token": session_token,
        "Content-Type": "application/json"
    }
    
    cat_code = clasificacion.get("categoria_id", "C6")
    cat_glpi_id = MAPA_CATEGORIAS.get(cat_code, 1)
    urgencia = clasificacion.get("urgencia_calculada", 2)
    impacto = clasificacion.get("impacto_calculado", 2)
    prioridad = clasificacion.get("prioridad_glpi", 2)

    # Actualizamos categoría, urgencia, impacto, prioridad y pasamos a estado En Curso (2)
    payload = {
        "input": {
            "id": ticket_id,
            "status": 2,  # 2 = En curso (asignado)
            "itilcategories_id": cat_glpi_id,
            "urgency": urgencia,
            "impact": impacto,
            "priority": prioridad
        }
    }
    
    try:
        resp = requests.put(f"{GLPI_URL}/Ticket/{ticket_id}", headers=headers, json=payload, timeout=10)
        if resp.status_code == 200:
            print(f"✓ Ticket #{ticket_id} actualizado con éxito a Categoría {cat_code} (Prioridad {prioridad})", flush=True)
            return True
        else:
            print(f"[ERROR Update Ticket #{ticket_id}]: HTTP {resp.status_code} - {resp.text}", flush=True)
    except Exception as e:
        print(f"[EXCEPCIÓN Update Ticket #{ticket_id}]: {e}", flush=True)
    return False

def ciclo_principal():
    print("=== MONITOR DE TRIAJE EN EJECUCIÓN CONTINUA ===", flush=True)
    while True:
        hora = time.strftime("%H:%M:%S")
        session_token = obtener_session_token()
        if session_token:
            tickets = obtener_tickets_nuevos(session_token)
            print(f"[{hora}] Escaneando GLPI... Tickets nuevos encontrados: {len(tickets)}", flush=True)
            
            if tickets:
                for t in tickets:
                    ticket_id = t.get("id")
                    titulo = t.get("name") or "Sin título"
                    descripcion = t.get("content") or ""

                    if not ticket_id:
                        continue

                    print(f"--> Procesando Ticket #{ticket_id}: {titulo}", flush=True)
                    
                    clasificacion = clasificar_con_ia(titulo, descripcion)
                    if clasificacion:
                        actualizar_ticket_glpi(session_token, ticket_id, clasificacion)
                    else:
                        print(f"[SKIP] No se pudo clasificar el Ticket #{ticket_id} en este ciclo.", flush=True)

            cerrar_session_token(session_token)
        else:
            print(f"[{hora}] [WARN] No se pudo abrir sesión con GLPI. Reintentando...", flush=True)
        
        time.sleep(30)

if __name__ == "__main__":
    try:
        ciclo_principal()
    except KeyboardInterrupt:
        print("\n[BOT DETENIDO]: Ejecución finalizada por el usuario.", flush=True)