/**
 * Puente OMIE: vincula WhatsApp escaneando el mismo tipo de QR que WhatsApp Web.
 * Solo escucha en 127.0.0.1 (esta PC). El repositorio ASP.NET envía mensajes aquí.
 */
const express = require('express');
const cors = require('cors');
const multer = require('multer');
const qrcode = require('qrcode');
const path = require('path');
const fs = require('fs');
const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');

const PORT = Number(process.env.PORT || 8765);
const CLAVE = (process.env.CLAVE_PUENTE || '').trim();
const tmpDir = path.join(__dirname, 'tmp_subidas');

if (!fs.existsSync(tmpDir)) fs.mkdirSync(tmpDir, { recursive: true });

const upload = multer({
  dest: tmpDir,
  limits: { fileSize: 25 * 1024 * 1024 }
});

let qrDataUrl = null;
let sesionLista = false;
let ultimoError = null;

const headless = (process.env.OMIE_PUPPETEER_HEADLESS || 'true').toLowerCase() !== 'false';

const client = new Client({
  authStrategy: new LocalAuth({ dataPath: path.join(__dirname, '.wwebjs_auth') }),
  puppeteer: {
    headless,
    defaultViewport: null,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--start-maximized',
      '--window-position=0,0',
      '--window-size=1920,1080'
    ]
  }
});

client.on('qr', async (qr) => {
  sesionLista = false;
  try {
    qrDataUrl = await qrcode.toDataURL(qr);
  } catch (e) {
    qrDataUrl = null;
    ultimoError = String(e && e.message ? e.message : e);
  }
});

client.on('ready', () => {
  sesionLista = true;
  qrDataUrl = null;
  ultimoError = null;
  console.log('[OMIE] WhatsApp conectado. Listo para enviar.');
});

client.on('authenticated', () => console.log('[OMIE] Autenticado.'));
client.on('auth_failure', (m) => {
  ultimoError = String(m);
  sesionLista = false;
  console.error('[OMIE] Fallo de autenticación:', m);
});
client.on('disconnected', (r) => {
  sesionLista = false;
  ultimoError = String(r);
  console.warn('[OMIE] Desconectado:', r);
});

client.initialize().catch((e) => {
  ultimoError = String(e && e.message ? e.message : e);
  console.error('[OMIE] No se pudo iniciar el cliente:', e);
});

const app = express();
app.use(cors({ origin: true }));
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

function checkClave(req, res, next) {
  if (!CLAVE) return next();
  if (req.get('X-Clave-Puente') === CLAVE) return next();
  return res.status(401).json({ ok: false, error: 'Clave del puente incorrecta o ausente.' });
}

app.get('/status', (req, res) => {
  res.json({
    sesionLista,
    qrDataUrl,
    mensaje: sesionLista
      ? 'Sesión activa. Ya puede enviar desde el repositorio.'
      : qrDataUrl
        ? 'Escanee el código QR con WhatsApp (Dispositivos vinculados).'
        : 'Iniciando cliente de WhatsApp…',
    error: ultimoError
  });
});

app.get('/', (req, res) => {
  const html = `<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>OMIE — WhatsApp (QR)</title>
<style>
  body{font-family:system-ui,sans-serif;max-width:520px;margin:2rem auto;padding:0 1rem;background:#f8faf8;}
  h1{font-size:1.25rem;color:#0d6e3b}
  .box{background:#fff;border-radius:12px;padding:1.25rem;box-shadow:0 2px 12px rgba(0,0,0,.08);}
  img{max-width:100%;height:auto;border-radius:8px;}
  .ok{color:#198754;font-weight:600;}
  .wait{color:#6c757d;}
  .err{color:#b02a37;}
</style></head><body>
  <h1>Repositorio OMIE — enlace WhatsApp</h1>
  <div class="box">
    <p id="msg" class="wait">Cargando estado…</p>
    <div id="qrwrap" style="text-align:center;margin-top:1rem;"></div>
  </div>
  <p class="wait" style="font-size:.85rem;margin-top:1rem;">Mantenga esta ventana abierta mientras usa el repositorio. La sesión se guarda en esta carpeta (.wwebjs_auth).</p>
  <script>
    async function poll(){
      try{
        const r = await fetch('/status');
        const j = await r.json();
        const msg = document.getElementById('msg');
        const wrap = document.getElementById('qrwrap');
        if(j.error){ msg.innerHTML = '<span class="err">'+j.error+'</span>'; wrap.innerHTML=''; return; }
        if(j.sesionLista){
          msg.innerHTML = '<span class="ok">✓ '+j.mensaje+'</span>';
          wrap.innerHTML = '';
        } else {
          msg.textContent = j.mensaje;
          if(j.qrDataUrl) wrap.innerHTML = '<img src="'+j.qrDataUrl+'" alt="QR"/>';
          else wrap.innerHTML = '';
        }
      }catch(e){ document.getElementById('msg').textContent = 'No se pudo leer el estado.'; }
    }
    poll();
    setInterval(poll, 2500);
  </script>
</body></html>`;
  res.type('html').send(html);
});

app.post('/enviar', checkClave, upload.single('archivo'), async (req, res) => {
  try {
    if (!sesionLista) {
      const msg = qrDataUrl
        ? 'WhatsApp aún no está vinculado: escanee el código QR de esta pantalla con su teléfono (Dispositivos vinculados) y espere el estado «listo» en verde. Luego vuelva a enviar.'
        : 'WhatsApp se está iniciando. Espere a que aparezca el código QR, escanéelo y espere «listo». Luego vuelva a enviar.';
      return res.status(503).json({ ok: false, error: msg });
    }
    const telefono = String(req.body.telefono || '').replace(/\D/g, '');
    const mensaje = String(req.body.mensaje || '');
    if (!telefono) {
      return res.status(400).json({ ok: false, error: 'Falta el número de destino (solo dígitos, con código de país).' });
    }
    const jid = telefono + '@c.us';
    const file = req.file;

    if (file && file.path) {
      const media = MessageMedia.fromFilePath(file.path);
      await client.sendMessage(jid, media, { caption: mensaje || 'Documento' });
      fs.unlink(file.path, () => {});
    } else {
      await client.sendMessage(jid, mensaje || 'Mensaje Repositorio OMIE');
    }
    return res.json({ ok: true });
  } catch (e) {
    const err = e && e.message ? e.message : String(e);
    return res.status(500).json({ ok: false, error: err });
  }
});

app.listen(PORT, '127.0.0.1', () => {
  console.log('[OMIE] Puente WhatsApp en http://127.0.0.1:' + PORT);
  if (CLAVE) console.log('[OMIE] Protegido con CLAVE_PUENTE (variable de entorno).');
});
