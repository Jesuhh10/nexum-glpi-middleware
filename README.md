# NEXUM AI Global — Middleware de Triaje Inteligente para GLPI

Middleware desarrollado en **Python** que conecta la API REST de **GLPI** con **Google Gemini AI** para automatizar la recepción, clasificación, enmascaramiento de datos sensibles y priorización de tickets de soporte técnico bajo estándares **ITIL v4**.

---

## 📋 Problema y Solución

En entornos de mesa de ayuda sin registros históricos estructurados ni categorización previa, la clasificación manual de solicitudes genera cuellos de botella y tiempos de respuesta inconsistentes.

Este middleware actúa como un servicio independiente en segundo plano que:
1. **Extrae** los tickets entrantes en estado *Nuevo* desde GLPI mediante su API REST.
2. **Protege la privacidad** enmascarando contraseñas y datos personales innecesarios antes de enviar el texto al modelo de lenguaje.
3. **Clasifica y prioriza** cada solicitud mediante ingeniería de *prompts* (enfoque *Zero-Shot* con catálogo ITIL), sin depender de datasets históricos previos.
4. **Aplica reglas de decisión y confianza** para asignar categorías automáticamente, solicitar confirmación al usuario o escalar incidentes críticos de seguridad de inmediato.

---

## ⚙️ Arquitectura y Flujo de Decisión

El servicio funciona como una pieza desacoplada entre la plataforma ITSM y el proveedor de IA:

```text
[GLPI (Tickets Nuevos)] ──▶ [Middleware Python (Enmascaramiento)] ──▶ [Google Gemini API]
                                                                              │
[Actualización Ticket & SLA] ◀── [Motor de Reglas y Confianza] ◀──────────────┘
```

### Taxonomía ITIL Implementada
* **3 Clases:** Incidente, Solicitud de servicio y Consulta.
* **6 Categorías y 19 Subcategorías** mapeadas con niveles de atención (**N1, N2 y N3**).

### Reglas de Negocio y Umbrales de Confianza
* **Seguridad Inmediata (`C6.1`):** Reportes de *phishing*, compromiso de cuentas o pérdida de equipos se escalan directamente a **Nivel N3** sin esperar confirmación.
* **Confianza Alta (>= 0.80):** Asignación automática de categoría, impacto, urgencia y cálculo de prioridad (**P1 a P4**).
* **Confianza Media (0.50 - 0.79):** Sugerencia asistida que requiere validación del usuario o agente.
* **Confianza Baja (< 0.50):** Enrutamiento a Soporte General (`C6.2`) para revisión y retroalimentación continua del catálogo.

---

## 🛠️ Stack Tecnológico

* **Lenguaje:** Python 3.10+
* **Integración ITSM:** GLPI REST API (`Session-Token` / `App-Token`)
* **Motor de IA:** Google Gemini API (`google-genai` / manejo de reintentos y tolerancia a fallos)
* **Gestión de Configuración:** `python-dotenv` (variables de entorno aisladas)
* **Marco Metodológico:** ITIL v4 (Gestión de Incidentes, Solicitudes y Niveles de Servicio - SLA)

---

## 📁 Estructura del Repositorio

```text
nexum-glpi-middleware/
├── bot-triaje.py       # Script principal de extracción, enmascaramiento, triaje y actualización en GLPI
├── requirements.txt    # Dependencias del proyecto
├── .env.example        # Plantilla de variables de entorno requeridas
└── .gitignore          # Exclusión de credenciales (.env) y archivos temporales
```

---

## 🚀 Instalación y Ejecución Local

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/Jesuhh10/nexum-glpi-middleware.git](https://github.com/Jesuhh10/nexum-glpi-middleware.git)
   cd nexum-glpi-middleware
   ```

2. **Crear y activar un entorno virtual (opcional pero recomendado):**
   ```bash
   python -m venv venv
   # En Windows:
   .\venv\Scripts\activate
   # En Linux/macOS:
   source venv/bin/activate
   ```

3. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configurar variables de entorno:**
   Crea un archivo `.env` en la raíz a partir de `.env.example` y completa tus credenciales:
   ```env
   GLPI_URL=[https://tu-instancia-glpi.com/apirest.php](https://tu-instancia-glpi.com/apirest.php)
   GLPI_APP_TOKEN=tu_app_token
   GLPI_USER_TOKEN=tu_user_token
   GEMINI_API_KEY=tu_api_key_de_gemini
   ```

5. **Ejecutar el middleware:**
   ```bash
   python bot-triaje.py
   ```

---

## 👨‍💻 Autor y Contexto del Proyecto

Desarrollado en el marco del proyecto de TI **Plataforma de Mesa de Ayuda Interna (ITSM) con Inteligencia Artificial — NEXUM AI Global**:
* **Kevin Bernal** — Analista de Requerimientos y Calidad (Definición de taxonomía ITIL, matriz de riesgos, matriz de SLA y Plan de Piloto con métricas de precisión).
* **Diego Cantillo** — Responsable Técnico (Arquitectura de integración y desarrollo del servicio de clasificación).
* **Camilo Correa** — Gerente de Proyecto (Planificación, presupuesto y evaluación financiera).
