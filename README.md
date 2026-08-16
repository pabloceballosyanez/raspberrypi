# Sense HAT Dashboard — deploy on Render (free tier works)

## 1. Create a GitHub repo and push this folder
```
git init
git add .
git commit -m "Sense HAT dashboard"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/sensehat-dashboard.git
git push -u origin main
```

## 2. Create the Web Service on Render
- dashboard.render.com → **New** → **Web Service**
- Connect your repo
- Name: `sensehat-dashboard` (or whatever)
- **Region**: any
- **Branch**: main
- **Runtime**: Python 3
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT`
- **Instance Type**: Free
- **Environment Variable** (IMPORTANT — this is the secret the Pi uses):
  - `API_KEY` = anything long and random, e.g. `tu-clave-super-secreta-123`
- Click **Create Web Service**

Wait ~2 minutes for the deploy. You get a public URL like:
`https://sensehat-dashboard.onrender.com`

## 3. Point the Pi at your URL
On the Pi, edit `/home/pabloceballos/render_sync.py` (or the systemd unit
`/etc/systemd/system/sensehat-render-sync.service`) and set:
- `RENDER_URL` = `https://sensehat-dashboard.onrender.com`
- `API_KEY` = the same secret you set on Render

Then restart the sync service:
```
sudo systemctl restart sensehat-render-sync
```

Verify with `curl https://sensehat-dashboard.onrender.com/healthz`
