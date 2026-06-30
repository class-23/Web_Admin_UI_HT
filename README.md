# QuantClaw 绠＄悊绔?
> QuantClaw 璁惧绠＄悊绯荤粺鐨勭嫭绔嬬鐞嗗悗鍙般€?>
> Django 4.2 LTS + DRF + PostgreSQL + 鍘熺敓 HTML/CSS/JS 鍗曢〉搴旂敤銆?
---

## 鐩綍

- [椤圭洰姒傝堪](#椤圭洰姒傝堪)
- [鎶€鏈爤](#鎶€鏈爤)
- [椤圭洰缁撴瀯](#椤圭洰缁撴瀯)
- [蹇€熷紑濮嬶紙鏈湴寮€鍙戯級](#蹇€熷紑濮嬫湰鍦板紑鍙?
- [Docker 閮ㄧ讲](#docker-閮ㄧ讲)
- [API 绔偣涓€瑙圿(#api-绔偣涓€瑙?
- [瑙掕壊涓庢潈闄怾(#瑙掕壊涓庢潈闄?
- [璁捐鍘熷垯](#璁捐鍘熷垯)
- [甯歌杩愮淮鍛戒护](#甯歌杩愮淮鍛戒护)
- [鐜鍙橀噺璇存槑](#鐜鍙橀噺璇存槑)

---

## 椤圭洰姒傝堪

QuantClaw 绠＄悊绔槸 QuantClaw 璁惧绠＄悊绯荤粺鐨?*绠＄悊鍛樼綉绔?*锛屼笌鐢ㄦ埛绔綉绔?*鍏变韩鍚屼竴涓?PostgreSQL 鏁版嵁搴?*锛屼絾浠ュ彧璇绘垨鍙楅檺鍐欏叆鐨勬柟寮忔搷浣滅幇鏈夋暟鎹〃锛屽悓鏃舵柊寤虹鐞嗗憳涓撳睘鐨勬暟鎹〃銆?
### 鏍稿績鍘熷垯

| 鍘熷垯 | 璇存槑 |
|------|------|
| **涓嶄慨鏀圭幇鏈夎〃缁撴瀯** | `users`銆乣devices`銆乣ssh_configs`銆乣settings` 鍥涘紶琛ㄧ殑缁撴瀯瀹屽叏涓嶅姩 |
| **鐙珛 Django 椤圭洰** | 绠＄悊鍛樼綉绔欐槸涓€涓嫭绔嬬殑 Django 椤圭洰锛屼笌鐢ㄦ埛绔綉绔欒В鑰?|
| **鍏辩敤鏁版嵁搴?* | 杩炴帴鍚屼竴涓?PostgreSQL `quantclaw` 鏁版嵁搴?|
| **ORM 鏄犲皠鐜版湁琛?* | 閫氳繃 `Meta.managed = False` 灏嗙幇鏈夎〃鏄犲皠涓?Django Model锛屽疄鐜板彧璇?瀹夊叏鍐欏叆 |
| **鏂板缓琛ㄥ綊 Django 绠＄悊** | `device_versions` 鍜?`admin_operation_logs` 鐢?Django Migration 绠＄悊 |

---

## 鎶€鏈爤

| 灞?| 鎶€鏈?| 鐗堟湰 | 璇存槑 |
|---|---|---|---|
| 鍚庣妗嗘灦 | Django | 4.2 LTS | 闀挎湡鏀寔鐗堟湰 |
| API 妗嗘灦 | Django REST Framework | 3.14+ | 搴忓垪鍖栥€佽璇併€佹潈闄愪綋绯?|
| 鏁版嵁搴?| PostgreSQL | 鈥?| 杩滅▼ PG锛?Panel / 瀹濆 閮ㄧ讲锛?|
| 鏁版嵁搴撻┍鍔?| psycopg2-binary | 2.9+ | 鈥?|
| 璁よ瘉鏂瑰紡 | Session + CSRF Token | 鈥?| 绠＄悊鍛樺悗鍙颁娇鐢?Session 璁よ瘉 |
| 瀵嗙爜鍝堝笇 | bcrypt | 4.0+ | 涓庣幇鏈?users 琛ㄥ瘑鐮佹牸寮忎竴鑷?|
| CORS | django-cors-headers | 4.0+ | 璺ㄥ煙瀹夊叏閰嶇疆 |
| 鍓嶇 | 鍘熺敓 HTML/CSS/JS锛堟棤妗嗘灦锛?| 鈥?| 鍗曢〉搴旂敤 SPA |
| 鍥捐〃 | Chart.js | 鈥?| 楗煎浘/鏌辩姸鍥?鎶樼嚎鍥?|
| 瀛椾綋 | Inter | 鈥?| 鐜颁唬鏃犺‖绾垮瓧浣?|
| 鍥炬爣 | SVG 鍐呰仈锛圚eroicons 椋庢牸锛?| 鈥?| 鈥?|
| WSGI 鏈嶅姟鍣?| Gunicorn | 22.0+ | 鐢熶骇鐜閮ㄧ讲 |
| 瀹瑰櫒鍖?| Docker + Docker Compose | 鈥?| 鍗曟湇鍔＄紪鎺?|

---

## 椤圭洰缁撴瀯

```
Web_Admin_UI_HT/
鈹溾攢鈹€ main.py                     # 涓€閿惎鍔ㄨ剼鏈紙鏈湴寮€鍙戯級
鈹溾攢鈹€ requirements.txt            # Python 渚濊禆
鈹溾攢鈹€ Dockerfile                  # 澶氶樁娈垫瀯寤猴紙builder + 杩愯闃舵锛?鈹溾攢鈹€ docker-compose.yml          # 鍗曟湇鍔＄紪鎺掞紙浠?web锛孌B 鍦ㄥ閮級
鈹溾攢鈹€ docker-entrypoint.sh        # 瀹瑰櫒鍏ュ彛锛氱瓑 PG 鈫?collectstatic 鈫?migrate 鈫?gunicorn
鈹溾攢鈹€ .env.example                # 鐜鍙橀噺妯℃澘
鈹?鈹溾攢鈹€ admin_backend/              # Django 椤圭洰
鈹?  鈹溾攢鈹€ manage.py
鈹?  鈹溾攢鈹€ admin_backend/          # 椤圭洰閰嶇疆鍖?鈹?  鈹?  鈹溾攢鈹€ settings.py         # 鍏ㄥ眬閰嶇疆
鈹?  鈹?  鈹溾攢鈹€ urls.py             # 鏍硅矾鐢?鈹?  鈹?  鈹溾攢鈹€ views.py            # index / healthz
鈹?  鈹?  鈹斺攢鈹€ wsgi.py / asgi.py
鈹?  鈹斺攢鈹€ apps/                   # 涓氬姟妯″潡
鈹?      鈹溾攢鈹€ common/             # 鍏叡宸ュ叿涓庡父閲?鈹?      鈹?  鈹溾攢鈹€ utils.py        # get_client_ip / write_operation_log
鈹?      鈹?  鈹溾攢鈹€ constants.py    # 瑙掕壊鐮併€佺姸鎬佺爜銆侀鑹叉槧灏?鈹?      鈹?  鈹斺攢鈹€ middleware.py   # GlobalExceptionMiddleware
鈹?      鈹溾攢鈹€ auth_app/           # 璁よ瘉 + 鐢ㄦ埛/璁惧绠＄悊
鈹?      鈹?  鈹溾攢鈹€ models.py       # User/Device/SshConfig/UserSetting/AdminOperationLog
鈹?      鈹?  鈹溾攢鈹€ views.py        # login/logout/me + 鐢ㄦ埛/璁惧 CRUD
鈹?      鈹?  鈹溾攢鈹€ backends.py     # SuperAdminBackend / AdminUserBackend
鈹?      鈹?  鈹溾攢鈹€ middleware.py   # AdminAuthMiddleware
鈹?      鈹?  鈹溾攢鈹€ permissions.py  # require_admin / require_superadmin 瑁呴グ鍣?鈹?      鈹?  鈹斺攢鈹€ serializers.py  # 鐢ㄦ埛/璁惧搴忓垪鍖栧櫒
鈹?      鈹溾攢鈹€ device_app/         # 璁惧鐗堟湰绠＄悊
鈹?      鈹?  鈹溾攢鈹€ models.py       # DeviceVersion锛圖jango 鍏ㄧ锛?鈹?      鈹?  鈹溾攢鈹€ views.py        # 鐗堟湰 CRUD + 鍙戝竷鍒囨崲
鈹?      鈹?  鈹斺攢鈹€ serializers.py
鈹?      鈹斺攢鈹€ dashboard_app/      # 浠〃鐩?鈹?          鈹溾攢鈹€ views.py        # 5 涓仛鍚堣鍥?鈹?          鈹斺攢鈹€ analytics.py    # 鍘熺敓 SQL 鑱氬悎鏌ヨ
鈹?鈹溾攢鈹€ frontend/                   # 鍓嶇闈欐€佽祫婧?鈹?  鈹溾攢鈹€ index.html              # 鍗曢〉闈?SPA
鈹?  鈹溾攢鈹€ css/                    # 11 涓?CSS 鏂囦欢
鈹?  鈹?  鈹溾攢鈹€ variables.css       # 璁捐浠ょ墝锛堥鑹层€侀棿璺濄€侀槾褰便€佸渾瑙掞級
鈹?  鈹?  鈹溾攢鈹€ reset.css           # CSS Reset
鈹?  鈹?  鈹溾攢鈹€ layout.css          # 甯冨眬鏍峰紡
鈹?  鈹?  鈹溾攢鈹€ login.css           # 鐧诲綍椤垫牱寮?鈹?  鈹?  鈹溾攢鈹€ sidebar.css         # 渚ф爮鏍峰紡
鈹?  鈹?  鈹溾攢鈹€ components.css      # 閫氱敤缁勪欢锛堟寜閽€佽〃鍗曘€佹ā鎬佹銆乀oast锛?鈹?  鈹?  鈹溾攢鈹€ user-management.css # 鐢ㄦ埛绠＄悊闈㈡澘鏍峰紡
鈹?  鈹?  鈹溾攢鈹€ device-version.css  # 璁惧鐗堟湰闈㈡澘鏍峰紡
鈹?  鈹?  鈹溾攢鈹€ dashboard.css       # 浠〃鐩橀潰鏉挎牱寮?鈹?  鈹?  鈹斺攢鈹€ responsive.css      # 鍝嶅簲寮忔柇鐐?鈹?  鈹溾攢鈹€ js/                     # JS 鏂囦欢
鈹?  鈹?  鈹溾攢鈹€ utils.js            # 宸ュ叿鍑芥暟
鈹?  鈹?  鈹溾攢鈹€ _pure_utils.js      # 绾嚱鏁板簱锛堝彲 Node 娴嬭瘯锛?鈹?  鈹?  鈹溾攢鈹€ api.js              # 鍏ㄩ儴 API 灏佽 + 缁熶竴鎷︽埅
鈹?  鈹?  鈹溾攢鈹€ user-management.js  # 鐢ㄦ埛鍒楄〃 + 璁惧 CRUD
鈹?  鈹?  鈹溾攢鈹€ dashboard.js        # Chart.js 鍥捐〃娓叉煋
鈹?  鈹?  鈹斺攢鈹€ version-check.js    # 鐢ㄦ埛绔増鏈娴嬶紙鍙澶栭儴宓屽叆锛?鈹?  鈹斺攢鈹€ assets/icons/           # SVG 鍥炬爣
鈹?鈹斺攢鈹€ docs/                       # 璁捐鏂囨。
    鈹溾攢鈹€ admin_backend_design.md
    鈹溾攢鈹€ admin_frontend_design.md
    鈹斺攢鈹€ docker_deployment.md
```

---

## 蹇€熷紑濮嬶紙鏈湴寮€鍙戯級

### 鍓嶇疆鏉′欢

- Python 3.11+
- 鍙闂殑 PostgreSQL 鏁版嵁搴擄紙`quantclaw`锛?
### 姝ラ

```bash
# 1. 鍏嬮殕椤圭洰
git clone <repo-url> Web_Admin_UI_HT
cd Web_Admin_UI_HT

# 2. 閰嶇疆鐜鍙橀噺
cp .env.example .env
# 缂栬緫 .env锛屽～鍏?PostgreSQL 杩炴帴淇℃伅

# 3. 鍒涘缓铏氭嫙鐜骞跺畨瑁呬緷璧?python -m venv .venv
.venv\Scripts\activate    # Windows
source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt

# 4. 涓€閿惎鍔?python main.py
```

鍚姩鍚庤闂?[http://127.0.0.1:8000/](http://127.0.0.1:8000/)銆?
### 鎵嬪姩鍚姩锛堟棤 main.py锛?
```bash
cd admin_backend
python manage.py migrate
python manage.py runserver 8000
```

### 鐢熸垚瓒呯骇绠＄悊鍛樺瘑鐮佸搱甯?
```bash
python admin_backend/manage.py generate_superadmin_hash --password=your_password
# 灏嗙敓鎴愮殑鍝堝笇濉叆 settings.py 鐨?SUPER_ADMINS 涓?```

### 杩愯娴嬭瘯

```bash
python admin_backend/manage.py test --settings=admin_backend.test_settings
```

---

## Docker 閮ㄧ讲

### 鏋勫缓涓庡惎鍔?
```bash
# 1. 閰嶇疆鐜鍙橀噺
cp .env.example .env
# 缂栬緫 .env锛屽～鍏?PostgreSQL 杩炴帴淇℃伅

# 2. 鏋勫缓骞跺惎鍔?docker compose up -d --build

# 3. 鏌ョ湅鏃ュ織
docker compose logs -f

# 4. 鍋滄
docker compose down
```

瀹瑰櫒鍚姩鍚庤闂?[http://localhost:8083/](http://localhost:8083/)锛堝涓绘満绔彛鏄犲皠锛夈€?
### 鍚姩娴佺▼锛坉ocker-entrypoint.sh锛?
1. 绛夊緟 PostgreSQL 灏辩华锛堟渶澶?120 绉掞級
2. 鏀堕泦 Django 闈欐€佹枃浠讹紙`collectstatic --noinput --clear`锛?3. 澶嶅埗鍓嶇璧勬簮锛坄css/js/assets/lib`锛夊埌 `STATIC_ROOT`
4. 鎵ц鏁版嵁搴撹縼绉伙紙`migrate --noinput`锛?5. 鍚姩 Gunicorn锛? workers 脳 2 threads锛?
### 涓€閿儴缃茶剼鏈?
```bash
# Windows 鈫?鏈嶅姟鍣?scp 涓婁紶
powershell -File deploy-upload.ps1

# 鏈嶅姟鍣ㄧ閮ㄧ讲锛堥渶 SSH 鐧诲綍鍚庢墽琛岋級
bash deploy-server.sh
```

---

## API 绔偣涓€瑙?
| 璺緞 | 鏂规硶 | 鏉冮檺 | 璇存槑 |
|---|---|---|---|
| `/api/auth/login/` | GET | 鍏紑 | 鑾峰彇 CSRF Token |
| `/api/auth/login/` | POST | 鍏紑 | 鐢ㄦ埛鐧诲綍 |
| `/api/auth/logout/` | POST | 鍏紑 | 閫€鍑虹櫥褰?|
| `/api/auth/me/` | GET | 闇€鐧诲綍 | 褰撳墠鐢ㄦ埛淇℃伅 + 璁惧鍒楄〃 |
| `/api/users/` | GET | 绠＄悊鍛?| 鍒嗛〉鐢ㄦ埛鍒楄〃 + KPI |
| `/api/users/<id>/` | GET | 绠＄悊鍛?| 鐢ㄦ埛璇︽儏 |
| `/api/users/<id>/role/` | PUT | 瓒呯骇绠＄悊鍛?| 淇敼鐢ㄦ埛瑙掕壊 |
| `/api/users/<id>/devices/` | POST | 绠＄悊鍛?| 娣诲姞璁惧 |
| `/api/users/<id>/devices/<did>/` | PUT | 绠＄悊鍛?| 淇敼璁惧 |
| `/api/users/<id>/devices/<did>/delete/` | DELETE | 绠＄悊鍛?| 鍒犻櫎璁惧 |
| `/api/device-versions/` | GET | 绠＄悊鍛?| 鐗堟湰鍒楄〃 |
| `/api/device-versions/create/` | POST | 绠＄悊鍛?| 鏂板鐗堟湰 |
| `/api/device-versions/<id>/` | PUT | 绠＄悊鍛?| 鏇存柊鐗堟湰 |
| `/api/device-versions/<id>/delete/` | DELETE | 绠＄悊鍛?| 鍒犻櫎鐗堟湰 |
| `/api/device-versions/<id>/toggle-publish/` | PUT | 绠＄悊鍛?| 鍒囨崲鍙戝竷鐘舵€?|
| `/api/device-versions/latest-published/` | GET | **鍏紑** | 鐢ㄦ埛绔増鏈娴?|
| `/api/dashboard/overview/` | GET | 绠＄悊鍛?| 姒傝 KPI |
| `/api/dashboard/device-status/` | GET | 绠＄悊鍛?| 璁惧鐘舵€侀ゼ鍥?|
| `/api/dashboard/device-model/` | GET | 绠＄悊鍛?| 璁惧鍨嬪彿鏌辩姸鍥?|
| `/api/dashboard/device-trends/` | GET | 绠＄悊鍛?| 璁惧鍙樺寲瓒嬪娍鎶樼嚎鍥?|
| `/api/dashboard/user-stats/` | GET | 绠＄悊鍛?| 鐢ㄦ埛璁惧缁熻 |
| `/healthz` | GET | 鍏紑 | 鍋ュ悍妫€鏌?|

### 缁熶竴鍝嶅簲鏍煎紡

```json
// 鎴愬姛
{ "code": 0, "message": "ok", "data": { ... } }

// 閿欒
{ "code": 400, "message": "鍙傛暟閿欒...", "data": null }
{ "code": 401, "message": "鏈櫥褰?..", "data": null }
{ "code": 403, "message": "鏉冮檺涓嶈冻...", "data": null }
{ "code": 500, "message": "鏈嶅姟鍣ㄩ敊璇?, "data": null }
```

---

## 瑙掕壊涓庢潈闄?
| 瑙掕壊 | 鏍囪瘑 | 鏉ユ簮 |
|---|---|---|
| 瓒呯骇绠＄悊鍛?| `role_super_admin` | `settings.SUPER_ADMINS` 纭紪鐮?|
| 绠＄悊鍛?| `role_adm_3k9p` | 鏁版嵁搴?`users` 琛?|
| 鏅€氱敤鎴?| `role_usr_8f7d` | 鏁版嵁搴?`users` 琛?|

### 鏉冮檺绾︽潫

- 瓒呯骇绠＄悊鍛?*鍙潵鑷?* `settings.SUPER_ADMINS` 纭紪鐮侀厤缃紝涓嶅彲閫氳繃 API 鍐欏叆
- 闃茶嚜鎴戦檷绾э細涓嶈兘淇敼鑷繁鐨勮鑹?- 鍒楄〃/璇︽儏鎺ュ彛**姘镐笉灞曠ず**瓒呯骇绠＄悊鍛樿处鍙?- 璁惧褰掑睘浠?`devices.phone == users.phone` 涓哄噯锛堝簲鐢ㄥ眰绾犳鍘嗗彶 `devices.user_id` 閿欎贡锛?
---

## 璁捐鍘熷垯

### 鍓嶇

- **鍗?HTML 鍗曢〉 SPA**锛氱函鍘熺敓 JS锛堟棤鍓嶇妗嗘灦锛?- **CSS 鍙橀噺椹卞姩**锛歚variables.css` 瀹氫箟棰滆壊銆侀棿璺濄€侀槾褰便€佸渾瑙掔瓑璁捐浠ょ墝锛屽叏绔欑粺涓€
- **鏁版嵁瀵嗛泦鍨嬩华琛ㄧ洏**锛氬鍥捐〃/鍗＄墖甯冨眬锛屼俊鎭瘑搴﹂珮锛岀┖闂村埄鐢ㄧ巼澶?- **鍝嶅簲寮?*锛氱Щ鍔ㄧ姹夊牎鑿滃崟 + 閬僵渚ф爮
- **Modern Elegance 闈涚传涓婚**锛氬搧鐗岃壊 `#6366F1`锛坕ndigo-500锛?
### 鍚庣

- **Session 璁よ瘉 + CSRF 淇濇姢**锛堥潪 JWT锛夛細绠＄悊鍛樺悗鍙扮敤鎴烽噺灏戯紝Session 鏇寸畝鍗曞畨鍏?- **涓棿浠堕摼璺?*锛欳orsMiddleware 鈫?Session 鈫?CSRF 鈫?鍏ㄥ眬寮傚父澶勭悊 鈫?璁よ瘉娉ㄥ叆
- **瀹¤鏃ュ織**锛氬叧閿搷浣滆褰曞埌 `admin_operation_logs` 琛?- **鏍囧噯鍖栧搷搴?*锛氱粺涓€鐨?`{ code, message, data }` 缁撴瀯

### 瀹夊叏淇濋殰

- 瓒呯骇绠＄悊鍛?*纭紪鐮侀厤缃?*锛堜笉鍙€氳繃 API 鍒涘缓鎴栦慨鏀癸級
- 璁惧鐢ㄦ埛褰掑睘鐢卞簲鐢ㄥ眰鎸?`phone` 瀛楁绾犳锛堝巻鍙叉暟鎹?`user_id` 閿欎贡锛?- CORS 鐧藉悕鍗曪紙榛樿 `localhost:8083`锛岀敓浜у煙鍚嶉渶鎵嬪姩閰嶇疆锛?- 鐢熶骇鐜 `DEBUG=False`+ 寮傚父缁熶竴杩斿洖 500锛堥槻 stacktrace 娉勬紡锛?
---

## 甯歌杩愮淮鍛戒护

```bash
# 鏁版嵁搴撹縼绉?python admin_backend/manage.py migrate --noinput

# 鏌ョ湅杩佺Щ璁″垝
python admin_backend/manage.py showmigrations --plan

# 鍒涘缓鏂拌縼绉?python admin_backend/manage.py makemigrations

# 鏀堕泦闈欐€佹枃浠?python admin_backend/manage.py collectstatic --noinput

# 鐢熸垚瓒呯骇绠＄悊鍛樺瘑鐮佸搱甯?python admin_backend/manage.py generate_superadmin_hash --password=<your_password>

# Django Shell
python admin_backend/manage.py shell

# 杩愯娴嬭瘯
python admin_backend/manage.py test --settings=admin_backend.test_settings
```

---

## 鐜鍙橀噺璇存槑

| 鍙橀噺鍚?| 榛樿鍊?| 璇存槑 |
|---|---|---|
| `DJANGO_SECRET_KEY` | 鈥?| Django 瀵嗛挜 |
| `DJANGO_DEBUG` | `False` | 璋冭瘯妯″紡 |
| `DJANGO_ALLOWED_HOSTS` | `localhost` | 鍏佽鐨勪富鏈哄悕 |
| `PG_HOST` | `localhost` | PostgreSQL 鍦板潃 |
| `PG_PORT` | `5432` | PostgreSQL 绔彛 |
| `PG_USER` | 鈥?| PostgreSQL 鐢ㄦ埛鍚?|
| `PG_PASSWORD` | 鈥?| PostgreSQL 瀵嗙爜 |
| `PG_DBNAME` | 鈥?| PostgreSQL 鏁版嵁搴撳悕 |
| `DJANGO_SESSION_COOKIE_AGE` | `2592000` | Session 鏈夋晥鏈燂紙绉掞紝榛樿 30 澶╋級 |
| `DJANGO_SESSION_COOKIE_SECURE` | `false` | Session Cookie Secure 鏍囧織 |
| `DJANGO_CSRF_COOKIE_SECURE` | `false` | CSRF Cookie Secure 鏍囧織 |
| `DJANGO_CORS_ALLOWED_ORIGINS` | `http://localhost:8083,http://127.0.0.1:8083` | CORS 璺ㄥ煙鐧藉悕鍗?|
| `DJANGO_NUM_PROXIES` | `0` | 鍙嶄唬璺虫暟锛堢敤浜?IP 鑾峰彇锛?|
| `GUNICORN_WORKERS` | `4` | Gunicorn worker 鏁?|
| `GUNICORN_THREADS` | `2` | Gunicorn 绾跨▼鏁?|
| `GUNICORN_LOG_LEVEL` | `info` | Gunicorn 鏃ュ織绾у埆 |

---

## License

鏈」鐩负 QuantClaw 璁惧绠＄悊绯荤粺鐨勫唴閮ㄧ鐞嗗伐鍏枫€?
