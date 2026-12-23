# FoodShare – Food Waste Donation Management System

## Project Overview
FoodShare is a web-based Food Waste Donation Management System developed using Python Flask and SQLite. The main objective of this project is to reduce food wastage by connecting food donors with volunteers and people who need food.

The system allows donors to upload details of surplus food, volunteers to request food donations, and administrators to manage users, donations, and pickup verification.

## Objectives
- Reduce food wastage.
- Connect food donors with people in need.
- Make food donation management simple and efficient.
- Track food donations and collection status.
- Promote social responsibility and environmental sustainability.

## Features
- User Registration and Login
- Role-Based Access (Admin, Donor, Volunteer)
- Add, Edit and Delete Food Donations
- Search and Filter Donations
- Food Expiry Alerts
- Donation Request Management
- Admin Approval and Rejection
- QR Code Pickup Verification
- Impact Dashboard with Charts
- Donation History
- CSV Report Download
- Admin User Management

## Technologies Used
- **Frontend:** HTML, CSS, Bootstrap
- **Backend:** Python, Flask
- **Database:** SQLite
- **Charts:** Chart.js
- **QR Code:** Python QRCode Library
- **Development Tool:** Visual Studio Code

## Installation and Setup

### 1. Clone the Repository
```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### 2. Open the Project Folder
```bash
cd FoodShare
```

### 3. Install Required Libraries
```bash
python -m pip install flask "qrcode[pil]"
```

### 4. Run the Application
```bash
python app.py
```

### 5. Open in Browser
```text
http://127.0.0.1:5000/
```

## Default Admin Login
- **Email:** admin@foodshare.com
- **Password:** Admin@123

Change the default password before using the application beyond local demonstration.

## Project Structure
```text
FoodShare/
│
├── app.py
├── foodshare_final.db
└── README.md
```

The SQLite database is created automatically when the application runs for the first time.

## Future Enhancements
- Mobile application integration.
- Location-based donor and volunteer matching.
- Email and SMS notifications.
- AI-based food demand prediction.
- Integration with NGOs and charitable organizations.

## Conclusion
FoodShare provides a simple and effective platform for managing food donations. By connecting donors, volunteers, and administrators, the system helps reduce food wastage and supports people in need. It encourages responsible food sharing and contributes to a sustainable society.

## Developed For
Academic Mini Project

**Project Title:** FoodShare – Food Waste Donation Management System
