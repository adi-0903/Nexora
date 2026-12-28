import os
import secrets
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from apps.users.models import User

users_to_create = [
    # Teachers
    {'name': 'Ram Kumar', 'email': 'ramkumar@nexora.com', 'role': 'teacher'},
    {'name': 'Shyam Singh', 'email': 'shyamsharma@nexora.com', 'role': 'teacher'},
    {'name': 'Sita Devi', 'email': 'sitapuri@nexora.com', 'role': 'teacher'},
    {'name': 'Geeta Rao', 'email': 'geetajoshi@nexora.com', 'role': 'teacher'},
    # Students
    {'name': 'Arjun Patel', 'email': 'arjunpatel@nexora.com', 'role': 'student'},
    {'name': 'Krishna Iyer', 'email': 'krishnaiyer@nexora.com', 'role': 'student'},
    {'name': 'Meera Bai', 'email': 'meerabai@nexora.com', 'role': 'student'},
    {'name': 'Radha Sharma', 'email': 'radhasharma@nexora.com', 'role': 'student'},
]

# Read password from env var; generate a strong random password per user if unset.
shared_seed_password = os.environ.get('SEED_USER_PASSWORD')

created_users = []

print("Seeding users...")

for user_data in users_to_create:
    email = user_data['email']
    name = user_data['name']
    role = user_data['role']
    password = shared_seed_password or secrets.token_urlsafe(16)

    if User.objects.filter(email=email).exists():
        user = User.objects.get(email=email)
        user.set_password(password)
        user.role = role
        user.save()
        created_users.append({'email': email, 'role': role, 'status': 'updated'})
    else:
        User.objects.create_user(email=email, password=password, name=name, role=role)
        created_users.append({'email': email, 'role': role, 'status': 'created'})

print("\n--- USER CREDENTIALS ---")
for u in created_users:
    print(f"Role: {u['role']:8} | Email: {u['email']:25} | Password: [PROTECTED]")
