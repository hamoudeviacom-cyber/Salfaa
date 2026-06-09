# 🎭 بوت برا السالفة (Discord Imposter Bot)

بوت ديسكورد للعبة **"برا السالفة" (The Imposter)** الشهيرة:
- ٤ لاعبين، ٣ منهم يعرفون **كلمة سرّ** موحّدة، وواحد **برا السالفة** ما يعرف شي
- يناقشون، يوصفون، والبرا يحاول يخمن أو يخدعهم!

## ✨ المميزات
- ✅ **قناة خاصة** + **رول مؤقت** — ما يقدر يدخل غير اللاعبين
- ✅ **flag 64 (ephemeral)** — الكلمات تظهر للّاعب بس
- ✅ يبدأ أوتوماتيك لما يكتمل ٤ لاعبين
- ✅ تايمر نقاش (دقيقتين) ثم تصويت
- ✅ تنظيف أوتوماتيك — القناة والرول ينحذفون بعد الجولة
- ✅ أوامر سلاش: `/play`، `/cancel`، `/ping`

## 🚀 التشغيل على Railway

### ١) أنشئ البوت في Discord
1. روح [Discord Developer Portal](https://discord.com/developers/applications)
2. **New Application** → سمّه مثلاً "برا السالفة"
3. **Bot** → **Reset Token** → انسخ التوكن
4. فعّل **Privileged Intents**:
   - ✅ Presence Intent
   - ✅ Server Members Intent  
   - ✅ Message Content Intent
5. **OAuth2 → URL Generator**:
   - Scopes: `bot`، `applications.commands`
   - Permissions: `Administrator` (أبسط حل) أو:
     - Manage Roles, Manage Channels, Send Messages, Read Messages, View Channels, Use Slash Commands
6. انسخ الرابط وافتحه لإضافة البوت لسيرفرك

### ٢) ارفع على GitHub
```bash
git init
git add .
git commit -m "first commit"
git branch -M main
git remote add origin https://github.com/YOUR_USER/bara-al-salfa-bot.git
git push -u origin main
```

### ٣) انشر على Railway
1. روح [railway.app](https://railway.app) وسجّل دخول بـ GitHub
2. **New Project** → **Deploy from GitHub repo** → اختر الريبو
3. **Variables** → أضف:
   - `DISCORD_TOKEN` = التوكن اللي نسخته
4. Railway بيكشف تلقائياً إنه Python ويبني ويشغّل البوت 🎉

## 🎮 طريقة اللعب
1. أي شخص يكتب `/play` في أي قناة
2. يظهر embed فيه زر **🎮 انضمام** — ٤ لاعبين يضغطون
3. لما يكتمل العدد، البوت:
   - ينشئ قناة `🔒-برا-السالفة` خاصة باللاعبين
   - ينشئ رول `🎭 لاعب برا السالفة` ويضيفهم فيه
   - يرسل رسالة في القناة فيها زر "🔍 شوف كلمتي" (ephemeral)
4. اللاعبين يضغطون الزر، يشوفون كلمتهم (موحّدة لـ ٣، و"أنت برا السالفة" للرابع)
5. يناقشون بدقيقتين، بعدها التصويت بأزرار
6. النتيجة تُكشف + القناة والرول ينحذفون أوتوماتيك

## 🛠️ تشغيل محلي (اختياري)
```bash
python -m venv venv
source venv/bin/activate  # أو venv\Scripts\activate على Windows
pip install -r requirements.txt
export DISCORD_TOKEN=your_token_here  # أو set على Windows
python bot.py
```

## 📁 هيكل المشروع
```
.
├── bot.py            # الكود الرئيسي
├── words.json        # قائمة الكلمات
├── requirements.txt  # المكتبات
├── Procfile          # إعدادات Railway/Render/Heroku
├── runtime.txt       # نسخة Python
├── railway.json      # إعدادات Railway
└── README.md         # هذا الملف
```

## ➕ إضافة كلمات
عدّل `words.json` وأضف أي كلمات تبيها (حيوانات، نباتات، أكل، أماكن، أشياء…) — البوت يقرأها تلقائياً.

---

صنع بـ ❤️ بطلب من مستخدم Mavis 🚀
