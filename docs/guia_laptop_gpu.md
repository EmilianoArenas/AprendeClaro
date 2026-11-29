## Paso 1: Instalar Ollama y descargar el modelo (una sola vez)
1. Descargar e instalar **Ollama** desde: https://ollama.com/download
2. Abrir una terminal (PowerShell o CMD) y descargar el modelo:
   ```bash
   ollama pull qwen2.5:7b
   ```
   *(Si quieres que responda todavía más rápido, también puedes usar `ollama pull qwen2.5:3b`).*

## Paso 2: Instalar Cloudflare Tunnel (`cloudflared`) (una sola vez)
En PowerShell:
```powershell
winget install --id Cloudflare.cloudflared -e --accept-package-agreements --accept-source-agreements
```

## Paso 3: Encender todo antes del demo
1. Asegurar de que **Ollama** esté abierto (se ve el ícono de la llama junto al reloj de Windows; si no, ejecutar `ollama serve` en una terminal).
2. En otra terminal, abrir el túnel:
   ```bash
   cloudflared tunnel --url http://localhost:11434
   ```
3. Copiar la URL HTTPS que aparece en pantalla (algo como `https://algo-aleatorio.trycloudflare.com`) y pasársela al encargado de Cloud Run.

> **Importante:** No cierres esa ventana del túnel mientras dure el demo. Al terminar, con cerrarla (`Ctrl+C`) se corta el acceso.

---

## Paso 4: Conectar Cloud Run al túnel (lo hace quien tiene `gcloud`)
Ejecutar este comando reemplazando `<URL-DEL-TUNEL>` por la URL que generó `cloudflared`:

```bash
gcloud run services update aprende-claro ^
  --project aprendeclaro-prod-2026 ^
  --region us-central1 ^
  --update-env-vars "IA_PROVEEDOR=local,IA_RESPALDO=ninguno,OLLAMA_URL=<URL-DEL-TUNEL>,OLLAMA_MODELO=qwen2.5:7b"
```

*(Si al terminar el demo quieren volver a Gemini, basta con cambiar `IA_PROVEEDOR=gemini` y agregar `GEMINI_API_KEY=...`).*
