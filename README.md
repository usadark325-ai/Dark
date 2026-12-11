# Dark Userbot Hoster - VPS Deployment Guide

## Files Included
- `darkapi.py` - Main bot & userbot hosting script
- `requirements.txt` - Required Python dependencies
- `README.md` - Setup & VPS hosting guide

---

## Step-by-Step VPS Setup (Ubuntu / Debian)

### 1. Update System & Install Python / Screen / FFmpeg
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3 python3-pip python3-venv screen ffmpeg git -y
```

### 2. Extract the ZIP File
```bash
sudo apt install unzip -y
unzip darkapi_vps_pack.zip -d darkbot
cd darkbot
```

### 3. Create & Activate Virtual Environment (Recommended)
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Requirements
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
*(Note: If you want `.ai` / `.airoast` local GPT-2 features and your VPS has at least 4GB RAM, run `pip install transformers torch` as well.)*

### 5. Run 24/7 in Background using `screen`
```bash
screen -S darkbot
python3 darkapi.py
```
To detach from screen without stopping the bot: press **`Ctrl + A`**, then **`D`**.

To check logs again later:
```bash
screen -r darkbot
```

---

## Optional: Run as a Systemd Service (Auto-Restart on Reboot)
Create a service file:
```bash
sudo nano /etc/systemd/system/darkbot.service
```
Paste the following (adjust `/root/darkbot` if your path is different):
```ini
[Unit]
Description=Dark Userbot Hoster
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/darkbot
ExecStart=/root/darkbot/venv/bin/python3 /root/darkbot/darkapi.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable darkbot
sudo systemctl start darkbot
sudo systemctl status darkbot
```
