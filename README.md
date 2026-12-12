# TaskManager API

Hesap, proje, ekip ve görev yönetimi için ASP.NET Core REST API. .NET 10 LTS, EF Core, PostgreSQL/Npgsql, JWT ve Serilog kullanır.

## Yerel kurulum

1. .NET 10 SDK ve bir PostgreSQL veritabanı hazırla. Komutları depo kökünde çalıştır:
   ```bash
   dotnet restore TaskManager.sln
   dotnet tool restore
   ```
2. Gerçek değerleri repoya yazmadan yerel ortam değişkenlerini ayarla. Aşağıdaki örnek Bash içindir; bağlantı dizesini kendi yerel test veritabanına göre değiştir.
   ```bash
   export ConnectionStrings__PostgresConnection='Host=localhost;Port=5432;Database=taskmanager_dev;Username=local_user;Password=<LOCAL_DB_PASSWORD>'
   export Jwt_Token__SecretKey="$(openssl rand -hex 64)"
   export Jwt_Token__Issuer='TaskManagerApi'
   export Jwt_Token__Audience='TaskManagerClient'
   export Jwt_Token__ExpirationMins=10
   export Jwt_Token__RefreshTokenExpirationHours=24
   ```
3. Bu depo dalı EF migration dosyalarını içermiyor. **Yalnızca yeni, boş bir geliştirme veritabanı** için:
   ```bash
   dotnet ef migrations add InitialCreate --project TaskManager/TaskManager.csproj
   dotnet ef database update --project TaskManager/TaskManager.csproj
   ```
   Mevcut bir kurulumda yeni bir başlangıç migration'ı uygulama; o kurulumun migration geçmişini kullan.
4. Uygulamayı başlat:
   ```bash
   ASPNETCORE_ENVIRONMENT=Development dotnet run --project TaskManager/TaskManager.csproj --no-launch-profile --urls http://localhost:8080
   ```
   Swagger: <http://localhost:8080/swagger>. Swagger yalnızca Development ortamında açıktır.

## Docker

Aşağıdaki komutları depo kökünde çalıştır. Önce veritabanı şemasını yukarıdaki gibi hazırla. `taskmanager.env` dosyasına yukarıdaki altı yapılandırma anahtarını `ANAHTAR=değer` biçiminde yaz; dosyayı commit etme. Bağlantı dizesindeki PostgreSQL adresi konteyner içinden erişilebilir olmalı. PostgreSQL başka bir konteynerdeyse ikisini aynı Docker ağına al ve veritabanı servis adını kullan.

```bash
docker build --pull -f TaskManager/Dockerfile -t taskmanager:net10 .
docker run --rm --env-file taskmanager.env -e ASPNETCORE_ENVIRONMENT=Development -p 127.0.0.1:8080:8080 taskmanager:net10
```

## Otomatik kontroller

GitHub Actions, pull request'lerde Release derlemesini ve Docker imajını doğrular. Aynı API testi hem yayımlanan uygulamada hem konteynerde geçici PostgreSQL ile çalışır. Canlıya dağıtım yapmaz ve canlı veritabanı bilgisi kullanmaz.

API yerelde Development modunda boş bir test veritabanıyla çalışıyorsa aynı testi `python3 tests/smoke_test.py --port 8080` komutuyla çalıştırabilirsin. Test deneme kayıtları oluşturur; canlı veritabanında çalıştırma. İstekleri tek tek denemek için [TaskManager.http](TaskManager/TaskManager.http) dosyasını kullan.

### Endpointler


Tüm korumalı endpointler `Authorization: Bearer <token>` header'ı gerektirir.
Register,Login,Refresh dışındaki tüm endpointler korumalıdır.

### Kullanıcı İşlemleri

| POST  `/api/User/Register` | Yeni kullanıcı kaydı
| POST  `/api/User/Login` | Giriş yap, token al 
| POST  `/api/User/RefreshToken` | Access token yenile 
| PUT   `/api/User/UpdatePassword` | Şifre güncelle 
| POST   `/api/User/LogoutAll` | Tüm oturumları kapat 

### Proje İşlemleri

| POST    `/api/Project` | Yeni proje oluştur 
| GET     `/api/Project` | Projeleri listele
| GET     `/api/Project/ProjectInfo/{projectId}` | Proje detayını getir 
| PUT     `/api/Project/{projectId}` | Proje güncelle 
| DELETE  `/api/Project/{projectId}` | Proje sil
| POST    `/api/Project/adduser`     | Projeye katılımcı ekle
| GET     `/api/Project/join/{pinCode}` | Projeye katıl

### Görev İşlemleri

| POST  `/api/Project/{projectId}/Tasks` | Görev ekle (liste) 
| PUT  `/api/Project/{taskId}/Tasks` | Görev güncelle
| DELETE  `/api/Project/{taskId}/Tasks` | Görev sil 

## Örnek İstekler

### Kayıt

```http
POST /api/User/Register
Content-Type: application/json

{
  "userName": "testuser",
  "password": "<TEST_PASSWORD>",
  "email": "test@example.com",
  "firstName": "Test",
  "lastName": "User"
}
```

### Giriş

```http
POST /api/User/Login
Content-Type: application/json

{
  "email": "test@example.com",
  "password": "<TEST_PASSWORD>"
}
```

### Proje Oluştur

```http
POST /api/Project
Authorization: Bearer <token>
Content-Type: application/json

{
  "header": "Proje Başlığı",
  "description": "Proje açıklaması"
}
```

### Görev Ekle

```http
POST /api/Project/{projectId}/Tasks
Authorization: Bearer <token>
Content-Type: application/json

[
  { "description": "Görev 1" },
  { "description": "Görev 2" }
]
```

### Token Yenile

```http
POST /api/User/RefreshToken
Content-Type: application/json

{
  "refreshToken": "refresh_token_degeri"
}
```

## Notlar

- Access token süresi kısadır, süresi dolunca `/RefreshToken` endpoint'i ile yenilenebilir
- Şifre değiştirildiğinde tüm refresh tokenlar geçersiz kılınır
- Proje silme işlemi yalnızca proje sahibi tarafından yapılabilir
- Görev ekleme ve güncelleme işlemleri `Admin` ve `Participant` rolüne sahip kullanıcılar tarafından yapılabilir
- Katılımcı ekleme işlemleri sadece `Admin` rolüne sahip kullanıcılar tarafından yapılabilir

