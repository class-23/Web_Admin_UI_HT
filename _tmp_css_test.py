"""检查 CSS 文件请求情况"""
import urllib.request

css_files = [
    "reset.css", "variables.css", "layout.css", "login.css", "sidebar.css",
    "components.css", "user-management.css", "admin-management.css",
    "device-version.css", "dashboard.css", "responsive.css"
]

print("=== 直接请求 /css/xxx.css ===")
for css in css_files:
    url = f"http://127.0.0.1:8000/css/{css}"
    try:
        resp = urllib.request.urlopen(url)
        body = resp.read()
        print(f"  /css/{css}: {resp.status} ({len(body)} bytes, Content-Type: {resp.headers.get('Content-Type')})")
    except urllib.error.HTTPError as e:
        print(f"  /css/{css}: {e.code} {e.reason}")
    except Exception as e:
        print(f"  /css/{css}: ERROR {e}")

print()
print("=== 请求 /static/css/xxx.css（collectstatic 后目录） ===")
for css in css_files[:3]:
    url = f"http://127.0.0.1:8000/static/css/{css}"
    try:
        resp = urllib.request.urlopen(url)
        body = resp.read()
        print(f"  /static/css/{css}: {resp.status} ({len(body)} bytes)")
    except urllib.error.HTTPError as e:
        print(f"  /static/css/{css}: {e.code} {e.reason}")

print()
print("=== 检查 index.html 中实际渲染出来的 link href ===")
resp = urllib.request.urlopen("http://127.0.0.1:8000/")
body = resp.read().decode("utf-8")
import re
links = re.findall(r'<link[^>]*href="([^"]+)"', body)
for l in links:
    print(f"  {l}")