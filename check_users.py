from app import app, db, User

with app.app_context():
    print("--- DATABASE DIAGNOSIS ---")
    users = User.query.all()
    
    if len(users) == 0:
        print("❌ CRITICAL ERROR: The database is EMPTY.")
        print("   This means Registration is NOT working.")
        print("   Are you clicking 'Sign Up' or accidentally clicking 'Login'?")
    else:
        print(f"✅ Found {len(users)} User(s) in database:")
        for u in users:
            print(f"   -----------------------------")
            print(f"   ID:       {u.id}")
            print(f"   Username: '{u.username}'")
            print(f"   Password: '{u.password}'")
            print(f"   Income:   {u.income}")
            print(f"   -----------------------------")
            print("   (Use these EXACT details to login)")