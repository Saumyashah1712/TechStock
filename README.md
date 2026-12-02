# TechStock — Enterprise Inventory & Vendor Management System

TechStock is a Django-based inventory and vendor management platform with an integrated computer products storefront. It helps manage products, categories, vendors, customer orders, inventory operations, and online shopping through a centralized web application.

## 🚀 Features

### Inventory Management
- Product and category management
- Vendor management
- Product image and description management
- Inventory quantity tracking
- Inventory dashboard and reporting

### E-commerce Storefront
- Customer registration, login, and account management
- Product browsing and product details
- Shopping cart and quantity management
- Wishlist functionality
- Customer reviews and ratings
- Saved delivery addresses

### Order & Payment Management
- Checkout and delivery details
- Order placement and order history
- Order cancellation requests
- Razorpay payment gateway integration (test mode)
- Demo payment option
- Coupon and discount management

### Additional Features
- Customer feedback
- Password reset functionality
- Django administration panel with Jazzmin
- Responsive interface using Bootstrap

## 🛠️ Technologies Used

| Area | Technologies |
|---|---|
| Backend | Python, Django |
| Frontend | HTML5, CSS3, Bootstrap, JavaScript |
| Database | SQLite |
| Payment Gateway | Razorpay |
| UI & Icons | Bootstrap Icons, Jazzmin |
| Environment Management | Python dotenv |
| Version Control | Git, GitHub |

## 📁 Project Structure

```text
TechStock/
│
├── inventory/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   ├── views.py
│   └── urls.py
│
├── myproject/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── static/
│   ├── assets/
│   └── css/
│
├── templates/
├── .env.example
├── .gitignore
├── manage.py
└── requirements.txt
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Saumyashah1712/TechStock.git
cd TechStock
```

### 2. Create and activate a virtual environment

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root by copying `.env.example`.

```powershell
Copy-Item .env.example .env
```

Update `.env` with your own values:

```env
DJANGO_SECRET_KEY=your-django-secret-key

EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-gmail-app-password

RAZORPAY_KEY_ID=your-razorpay-key-id
RAZORPAY_KEY_SECRET=your-razorpay-secret
RAZORPAY_WEBHOOK_SECRET=your-webhook-secret
```

Never commit your actual `.env` file or expose private credentials.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

### 7. Run the development server

```bash
python manage.py runserver
```

Open the application in your browser:

```text
http://127.0.0.1:8000/
```

## 📸 Screenshots

### Products
![Product Listing](screenshots/products.png)

### Inventory Dashboard
![Inventory Dashboard](screenshots/dashboard.png)

### Product Details
![Product Details](screenshots/product-details.png)

### Shopping Cart
![Shopping Cart](screenshots/cart.png)

### Checkout
![Checkout](screenshots/checkout.png)

### My Orders
![My Orders](screenshots/my-orders.png)

## 💳 Payment Integration

TechStock integrates the Razorpay payment gateway in test mode. Configure your own Razorpay test credentials in the `.env` file to test payment functionality.

## 🔐 Security Notes

- Environment variables are used for sensitive configuration.
- The `.env` file is excluded from version control.
- The SQLite database and local virtual environment are excluded from the repository.
- Never publish live payment credentials or email passwords.

## 👨‍💻 Developer

**Saumya Shah**

GitHub: [@Saumyashah1712](https://github.com/Saumyashah1712)

## 📄 License

This project is available for learning and portfolio demonstration. Add a formal license before permitting reuse or redistribution.