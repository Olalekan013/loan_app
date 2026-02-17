from docx import Document

# Create a new Word document
doc = Document()

# Title
doc.add_heading("Loan Management System - User Manual", level=1)

# Student Info
doc.add_paragraph("Name: Lawal Razak Olalekan")
doc.add_paragraph("Matric Number: 220591180")
doc.add_paragraph("Course Code: CSC 394")
doc.add_paragraph("Department: Computer Science")
doc.add_paragraph("Faculty: Faculty of Science")
doc.add_paragraph("Date: October 2025")

doc.add_paragraph("\n")

# Section 1 - Introduction
doc.add_heading("1. Introduction", level=2)
doc.add_paragraph(
    "The Loan Management System is a web-based platform designed to help users apply for, "
    "manage, and track their loan activities efficiently. It provides an intuitive dashboard "
    "for both administrators and users, ensuring transparency and quick access to financial data."
)

# Section 2 - System Requirements
doc.add_heading("2. System Requirements", level=2)
doc.add_paragraph("• Python 3.8 or higher")
doc.add_paragraph("• Flask Framework")
doc.add_paragraph("• SQLite or MySQL Database")
doc.add_paragraph("• HTML, CSS, and JavaScript for the frontend")
doc.add_paragraph("• Web browser (e.g., Chrome, Firefox)")

# Section 3 - Installation Guide
doc.add_heading("3. Installation Guide", level=2)
doc.add_paragraph("1. Clone or download the project folder to your computer.")
doc.add_paragraph("2. Open the folder in VS Code.")
doc.add_paragraph("3. Create a virtual environment:")
doc.add_paragraph("   python -m venv venv")
doc.add_paragraph("4. Activate the virtual environment:")
doc.add_paragraph("   venv\\Scripts\\activate   (on Windows)")
doc.add_paragraph("5. Install all dependencies:")
doc.add_paragraph("   pip install -r requirements.txt")
doc.add_paragraph("6. Run the Flask app:")
doc.add_paragraph("   python app.py")
doc.add_paragraph("7. Open your browser and visit http://127.0.0.1:5000")

# Section 4 - System Features
doc.add_heading("4. System Features", level=2)
doc.add_paragraph("• User registration and login")
doc.add_paragraph("• Loan application and approval tracking")
doc.add_paragraph("• Admin dashboard for monitoring all loans")
doc.add_paragraph("• Repayment record management")
doc.add_paragraph("• ID verification and user data storage")

# Section 5 - How to Use
doc.add_heading("5. How to Use", level=2)
doc.add_paragraph("1. Launch the web app and register a new account.")
doc.add_paragraph("2. Log in using your credentials.")
doc.add_paragraph("3. Navigate to the 'Apply for Loan' page to submit a loan request.")
doc.add_paragraph("4. Check the status of your loan in your dashboard.")
doc.add_paragraph("5. Admin users can log in to approve, reject, or monitor loans.")

# Section 6 - Conclusion
doc.add_heading("6. Conclusion", level=2)
doc.add_paragraph(
    "The Loan Management System is built to simplify loan operations for individuals and organizations. "
    "It promotes efficient loan tracking, transparency, and easy repayment management."
)

# Save the file
output_file = "Loan_Management_System_User_Manual.docx"
doc.save(output_file)

print(f"✅ User Manual generated successfully: {output_file}")
