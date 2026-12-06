# Stage 1: Virtual Machine Deployment (Ubuntu + PostgreSQL + Nginx)

These repeatable installation steps deploy the **CareSlot Clinic Appointments** web application and PostgreSQL database directly on the Ubuntu VM (`192.168.247.129`) and expose it on port `80` via Nginx so it opens in the host browser (`http://<VM_IP>`).

## 1. Install System Packages

```bash
sudo apt-get update
sudo apt-get install -y nginx postgresql postgresql-contrib python3 python3-venv python3-pip
```

## 2. Configure PostgreSQL Database

Start PostgreSQL and create the synthetic demo database and user:

```bash
sudo systemctl enable --now postgresql
sudo -u postgres psql -f stage1-vm/init_db.sql
```

*(Note: Change `clinic_demo_pass` in `init_db.sql` and `clinic-app.service` for any non-demo environment; never commit real passwords.)*

## 3. Install the Web Application

```bash
sudo mkdir -p /opt/clinic-app
sudo cp -r app/* /opt/clinic-app/
sudo python3 -m venv /opt/clinic-app/venv
sudo /opt/clinic-app/venv/bin/pip install --no-cache-dir -r /opt/clinic-app/requirements.txt
sudo chown -R www-data:www-data /opt/clinic-app
```

## 4. Register the Systemd Service

```bash
sudo cp stage1-vm/clinic-app.service /etc/systemd/system/clinic-app.service
sudo systemctl daemon-reload
sudo systemctl enable --now clinic-app
sudo systemctl status clinic-app --no-pager
```

## 5. Configure Nginx Reverse Proxy

```bash
sudo cp stage1-vm/nginx-clinic.conf /etc/nginx/sites-available/clinic-app
sudo ln -sf /etc/nginx/sites-available/clinic-app /etc/nginx/sites-enabled/clinic-app
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl reload nginx
```

## 6. Verify from VM and Host Browser

On the VM:
```bash
curl -s http://127.0.0.1/health
```

From the host browser:
- Open `http://<VM_IP>/` (e.g. `http://192.168.247.129/`).
