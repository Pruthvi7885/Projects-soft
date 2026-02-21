import os

print("--- LOAN PROJECT DIAGNOSTIC ---")
cwd = os.getcwd()
print(f"Current Folder: {cwd}")

if os.path.exists("templates"):
    print("✅ 'templates' folder found.")
    files = os.listdir("templates")
    required = ['base.html', 'index.html', 'login.html', 'register.html', 'otp.html', 'dashboard.html', 'add_bank.html']
    
    for f in required:
        if f in files:
            print(f"   ✅ {f} found")
        else:
            print(f"   ❌ {f} MISSING! Please create this file.")
else:
    print("❌ ERROR: 'templates' folder is missing. Create it next to app.py")