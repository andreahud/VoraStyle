# Auth Testing Playbook

Step 1: MongoDB Verification
```
mongosh
use test_database
db.users.find({role: "admin"}).pretty()
```

Step 2: API Testing
```
curl -c cookies.txt -X POST $BACKEND_URL/api/auth/login -H "Content-Type: application/json" -d '{"email":"admin@moodly.com","password":"Admin@123"}'
curl -b cookies.txt $BACKEND_URL/api/auth/me
```
