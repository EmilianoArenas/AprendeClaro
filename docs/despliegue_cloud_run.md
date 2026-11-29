# Despliegue a producción en Google Cloud Run (capa gratuita)

## 1. Requisitos previos
- Tener cuenta de Google Cloud con **Google Cloud CLI (`gcloud`)** instalado.
- *(Opcional pero recomendado para guardar progreso entre reinicios)*: Crear una base de datos PostgreSQL gratuita (por ejemplo en **Neon** o **Supabase**) y copiar su `DATABASE_URL`. Si no se define `DATABASE_URL`, usará SQLite temporal en el contenedor (ideal para demos).

## 2. Subir la aplicación a Cloud Run
Desde la carpeta `AprendeClaro-main`:

```bash
gcloud run deploy aprende-claro \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 512Mi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 2 \
  --timeout 300 \
  --no-cpu-throttling
```

> `--no-cpu-throttling` permite que la generación en segundo plano de las tareas del tutor siga corriendo mientras se procesa la respuesta.

## 3. Variables de entorno en Cloud Run
Configúralas en **Cloud Run → Editar y desplegar nueva revisión → Variables y secretos**:

```env
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=<genera-una-clave-larga-aleatoria>
DJANGO_ALLOWED_HOSTS=.run.app,tudominio.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://*.run.app,https://tudominio.com
```

### Para conectar el modelo local de la laptop con GPU (demo)
1. En la laptop con GPU, inicia Ollama y abre el túnel:
   ```bash
   cloudflared tunnel --url http://localhost:11434
   ```
2. Agrega en Cloud Run:
   ```env
   IA_PROVEEDOR=local
   IA_RESPALDO=ninguno
   OLLAMA_URL=https://<tu-url-de-trycloudflare>.trycloudflare.com
   OLLAMA_MODELO=qwen2.5:7b
   ```

## 4. Conectar tu dominio y HTTPS
En **Cloud Run → Dominios personalizados (Custom Domains)** (o mediante Cloudflare apuntando CNAME a `ghs.googlehosted.com`):
- Cloud Run entrega **HTTPS automático**, requisito indispensable para que el navegador permita usar el **micrófono** en el Nivel 13 de Español (*Pronunciación*).
