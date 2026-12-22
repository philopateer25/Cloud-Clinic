# خطوات تشغيل المشروع بالترتيب (Quick Run Guide)

> **بيانات الـ VM الشغالة في VMware Workstation:**
> - **اسم الـ VM:** `ubuntu-careslot`
> - **IP:** `192.168.247.137`
> - **المستخدم / الباسورد:** استخدم بيانات الدخول الخاصة بالـ VM (لا تحفظها في المستودع)
> - **دخول الأدمن داخل الموقع:** `admin` / `cloud`

---

## الخطوة 1: فتح الـ VM والدخول على مجلد المشروع

1. افتح **`ubuntu-careslot`** في VMware Workstation (أو ادخل من PowerShell في الويندوز):
   ```powershell
   ssh YOUR_VM_USER@192.168.247.137
   ```
2. انتقل لمجلد المشروع:
   ```bash
   cd ~/Cloud_project
   ```

---

## الخطوة 2: تشغيل / فحص Stage 1 (Virtual Machine)

فحص خدمات النظام (`postgresql` + `clinic-app` + `nginx`):
```bash
systemctl is-active postgresql clinic-app nginx
curl -s http://127.0.0.1/health; echo ""
```
- **لو خدمة واقفة أعد تشغيلها:**
  ```bash
  sudo systemctl restart postgresql clinic-app nginx
  ```
- **الفتح من متصفح الويندوز:** `http://192.168.247.137/`

---

## الخطوة 3: تشغيل / فحص Stage 2 (Docker Containers)

فحص الحاويات أو إعادة تشغيلها:
```bash
docker ps --filter "name=clinic-"
curl -s http://127.0.0.1:8080/health; echo ""
```
- **لإعادة تشغيل Stage 2 بالكامل من السكربت:**
  ```bash
  ./stage2-containers/docker-commands.sh
  ```
- **لفحص استهلاك الرام (Table 7):**
  ```bash
  docker stats --no-stream clinic-web clinic-db
  ```
- **الفتح من متصفح الويندوز:** `http://192.168.247.137:8080/`

---

## الخطوة 4: تشغيل Stage 3 (Kubernetes على Minikube)

> **ملاحظة:** لو عايز تعرض Stage 3 كامل (DB + App جوا Minikube):
```bash
./stage3-kubernetes/k8s-commands.sh
```
السكربت ده هيشغّل Minikube، ويرفع الصور، وينشر `clinic-db` و`clinic-app` (2 Pods)، ويختبر حذف Pod ثم يرفعهم إلى 4 Pods.

- فحص الخدمة من داخل الـ VM:
  ```bash
  curl -s http://$(minikube ip):30080/health; echo ""
  ```

---

## الخطوة 5: تشغيل Stage 4 (Hybrid — الوضع المطلوب في العرض النهائي)

> **ملاحظة:** ده بيشغّل قاعدة البيانات على الـ VM (Stage 1) والتطبيق على Kubernetes (Stages 2 + 3):
```bash
./stage4-hybrid/hybrid-commands.sh
```
السكربت ده بيعمل الآتي بالترتيب:
1. يجهّز PostgreSQL على الـ VM (`setup-vm-db.sh`).
2. يحذف قاعدة بيانات Stage 3 من Minikube.
3. ينشر الـ Pods متصلة بـ `DB_HOST=192.168.247.137`.
4. يحجز موعد تجريبي ويتأكد إنه اتسجّل في PostgreSQL على الـ VM.
5. يحذف Pod (Self-Healing) ويتأكد إن البيانات محفوظة، ثم يعمل Scaling من 2 إلى 4.

---

## الخطوة 6: فتح Kubernetes / Hybrid في متصفح الويندوز

بعد ما تخلص Stage 3 أو Stage 4، شغّل الأمر ده لتمرير البورت للويندوز:
```bash
kubectl port-forward --address 0.0.0.0 svc/clinic-app-svc 8081:80
```
- **الفتح من متصفح الويندوز:** `http://192.168.247.137:8081/`
- *(سيب التيرمينال ده مفتوح طول ما بتجرب من متصفح الويندوز، ولو حبيت تنفذ أوامر تانية افتح تيرمينال تاني أو اعمل `Ctrl+C` لما تخلص).*

---

## الخطوة 7: أوامر العرض المباشر أمام المعيد/الدكتور (Live Demo)

1. **عرض الـ Pods الشغالة (تختار المعيدة واحد منها):**
   ```bash
   kubectl get pods -l app=clinic-app -o wide
   ```
2. **اختبار Self-Healing المباشر (حذف Pod فجأة):**
   ```bash
   kubectl delete pod <اسم_الـ_Pod_المختار>
   kubectl get pods -l app=clinic-app -w
   ```
   *(اضغط `Ctrl+C` بعد ما الـ Pod الجديد يبقى `1/1 Running`)*.
3. **اختبار Scaling من 2 لـ 4 (أو رجوع لـ 2):**
   ```bash
   kubectl scale deployment clinic-app --replicas=4
   kubectl get pods -l app=clinic-app -o wide
   ```
4. **إثبات وجود البيانات في قاعدة بيانات الـ VM:**
   ```bash
   sudo -u postgres psql -d clinic_db -c "SELECT id, patient_name, appointment_date, time_slot, status FROM appointments ORDER BY id DESC LIMIT 10;"
   ```
