# Guía completa de Demo y Producción — AprendeClaro

Este documento reúne todo lo necesario para operar **AprendeClaro** en producción (`amraam.xyz`) y conectarlo con el modelo de IA local en la laptop con GPU.

---

## 1. Datos de producción (Google Cloud Run)
- **Proyecto GCP:** `aprendeclaro-prod-2026` *(independiente de `traductor-viejas-app`)*
- **Servicio Cloud Run:** `aprende-claro` (`us-central1`)
- **URL directa (HTTPS):** https://aprende-claro-1032948972887.us-central1.run.app
- **Dominio configurado en Django (`ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`):** `amraam.xyz`, `www.amraam.xyz`

---

## 2. Conectar el dominio `amraam.xyz` (una sola vez)
1. Abrir **Dominios personalizados de Cloud Run**:
   https://console.cloud.google.com/run/domains?project=aprendeclaro-prod-2026
2. Hacer clic en **Agregar asignación (Add Mapping)**:
   - **Servicio:** `aprende-claro` (`us-central1`)
   - **Dominio:** `amraam.xyz` *(opcional: repetir para `www.amraam.xyz`)*
3. Si es la primera vez con ese dominio en tu cuenta de Google, agregar el registro **TXT** que pida Search Console en tu proveedor de DNS para verificar propiedad.
4. Copiar en tu proveedor de DNS los registros que muestre Cloud Run:
   - **`amraam.xyz`:** registros **`A`** y **`AAAA`**.
   - **`www.amraam.xyz`:** registro **`CNAME`** → `ghs.googlehosted.com.`
5. Esperar ~15 minutos a que Cloud Run emita el certificado **HTTPS automático** (indispensable para que el navegador habilite el micrófono).

---

## 3. Paso a paso para el compañero (Laptop con GPU 8 GB VRAM)
> Tu compañero **no necesita** instalar Python, Django ni clonar el repositorio.

### Instalación (una sola vez)
1. Descargar e instalar **Ollama**: https://ollama.com/download
2. Abrir **PowerShell** y descargar el modelo ligero:
   ```powershell
   ollama pull qwen2.5:7b
   ```
   *(Alternativa aún más rápida: `ollama pull qwen2.5:3b`).*
3. Instalar **Cloudflare Tunnel (`cloudflared`)**:
   ```powershell
   winget install --id Cloudflare.cloudflared -e --accept-package-agreements --accept-source-agreements
   ```

### El día del demo
1. Verificar que **Ollama** esté abierto (ícono de la llama junto al reloj de Windows; si no, ejecutar `ollama serve`).
2. En **PowerShell**, iniciar el túnel:
   ```powershell
   cloudflared tunnel --url http://localhost:11434
   ```
3. Copiar la URL pública que imprime (ejemplo: `https://algo-aleatorio.trycloudflare.com`) y enviársela al encargado de Cloud Run.
4. **No cerrar** esa terminal mientras dure el demo. Al terminar, cerrarla con `Ctrl + C`.

---

## 4. Conectar Cloud Run a la laptop del compañero
Cuando tu compañero te pase la URL de `cloudflared`, ejecuta este comando desde tu terminal con `gcloud`:

```powershell
gcloud run services update aprende-claro --project aprendeclaro-prod-2026 --region us-central1 --update-env-vars "IA_PROVEEDOR=local,IA_RESPALDO=ninguno,OLLAMA_URL=<URL-DEL-TUNEL>,OLLAMA_MODELO=qwen2.5:7b"
```

> Si en algún momento quieres regresar a la API de Gemini:
> ```powershell
> gcloud run services update aprende-claro --project aprendeclaro-prod-2026 --region us-central1 --update-env-vars "IA_PROVEEDOR=gemini,GEMINI_API_KEY=<TU-CLAVE>"
> ```

---

## 5. Checklist rápido antes de presentar el demo
- [ ] Abrir **https://amraam.xyz** (o la URL `.run.app`) en **Chrome** o **Edge**.
- [ ] Probar **Español → Nivel 13: Pronunciación** y aceptar el permiso del micrófono (solo un botón **🎙️ Toca y di la palabra**, envío automático al terminar de hablar).
- [ ] Confirmar que `cloudflared` sigue corriendo en la laptop con GPU y probar crear una tarea corta desde el panel del tutor (`/tutor/`).
