import mysql.connector
import pandas as pd
import numpy as np
import csv
import os
from datetime import datetime

class UtilityPortal:
    def __init__(self):
        self.users_stack = []  # Stack for user sessions
        self.bill_queue = []   # Queue for bill processing
        self.db_connection = None
        self.csv_file = "utility_data.csv"
        self.connect_database()
        self.create_tables()
        self.create_csv_file()
    
    def connect_database(self):
        """Connect to MySQL database"""
        try:
            self.db_connection = mysql.connector.connect(
                host="localhost",
                user="utility_user",
                password="password123",
                database="utility_portal"
            )
            print("✅ Successfully connected to MySQL database!")
        except mysql.connector.Error as err:
            print(f"❌ Database connection failed: {err}")
            print("Please make sure MySQL is running and credentials are correct.")
            exit(1)
    
    def create_tables(self):
        """Create necessary tables in MySQL"""
        try:
            cursor = self.db_connection.cursor()
            
            # Create users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password VARCHAR(50) NOT NULL,
                    utility_type ENUM('electricity', 'water', 'gas') NOT NULL,
                    consumption DECIMAL(10,2) NOT NULL,
                    bill_amount DECIMAL(10,2) NOT NULL,
                    date_created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create bills_queue table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bills_queue (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) NOT NULL,
                    utility_type VARCHAR(20) NOT NULL,
                    consumption DECIMAL(10,2) NOT NULL,
                    bill_amount DECIMAL(10,2) NOT NULL,
                    processed BOOLEAN DEFAULT FALSE,
                    date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.db_connection.commit()
            print("✅ Database tables created successfully!")
            
        except mysql.connector.Error as err:
            print(f"❌ Table creation failed: {err}")
    
    def create_csv_file(self):
        """Create CSV file for backup"""
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, 'w', newline='') as file:
                writer = csv.writer(file)
                writer.writerow(['id', 'username', 'password', 'utility_type', 'consumption', 'bill_amount', 'date_created'])
    
    def bubble_sort_users(self, users_list):
        """Bubble sort implementation to sort users by consumption"""
        n = len(users_list)
        for i in range(n-1):
            for j in range(0, n-i-1):
                if users_list[j]['consumption'] > users_list[j+1]['consumption']:
                    users_list[j], users_list[j+1] = users_list[j+1], users_list[j]
        return users_list
    
    def register_user(self):
        """Register a new user and store data in MySQL and CSV"""
        print("\n--- User Registration ---")
        username = input("Enter username: ")
        password = input("Enter password: ")
        
        # Check if username already exists in MySQL
        cursor = self.db_connection.cursor()
        cursor.execute("SELECT username FROM users WHERE username = %s", (username,))
        if cursor.fetchone():
            print("❌ Username already exists! Please choose another.")
            return
        
        print("Utility types: 1.Electricity 2.Water 3.Gas")
        utility_choice = input("Choose utility (1-3): ")
        utility_types = {1: 'electricity', 2: 'water', 3: 'gas'}
        utility_type = utility_types.get(int(utility_choice), 'electricity')
        
        consumption = float(input("Enter consumption units: "))
        bill_amount = consumption * self.calculate_rate(utility_type)
        
        try:
            # Store in MySQL
            cursor.execute("""
                INSERT INTO users (username, password, utility_type, consumption, bill_amount)
                VALUES (%s, %s, %s, %s, %s)
            """, (username, password, utility_type, consumption, bill_amount))
            
            # Add to bills queue in MySQL
            cursor.execute("""
                INSERT INTO bills_queue (username, utility_type, consumption, bill_amount)
                VALUES (%s, %s, %s, %s)
            """, (username, utility_type, consumption, bill_amount))
            
            self.db_connection.commit()
            
            # Store in CSV for backup
            with open(self.csv_file, 'a', newline='') as file:
                writer = csv.writer(file)
                cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
                user_id = cursor.fetchone()[0]
                writer.writerow([user_id, username, password, utility_type, consumption, bill_amount, datetime.now()])
            
            user_data = {
                'username': username, 'utility_type': utility_type,
                'consumption': consumption, 'bill_amount': bill_amount
            }
            
            self.bill_queue.append(user_data)  # Add to processing queue
            print("✅ User registered successfully!")
            print(f"💰 Bill amount: ${bill_amount:.2f}")
            
        except mysql.connector.Error as err:
            print(f"❌ Registration failed: {err}")
            self.db_connection.rollback()
    
    def calculate_rate(self, utility_type):
        """Calculate rates for different utilities"""
        rates = {'electricity': 0.15, 'water': 0.10, 'gas': 0.20}
        return rates.get(utility_type, 0.15)
    
    def login_user(self):
        """User login functionality using MySQL"""
        username = input("Enter username: ")
        password = input("Enter password: ")
        
        cursor = self.db_connection.cursor()
        cursor.execute("SELECT username FROM users WHERE username = %s AND password = %s", (username, password))
        
        if cursor.fetchone():
            self.users_stack.append(username)  # Push to stack
            print(f"✅ Login successful! Welcome {username}")
            return True
        else:
            print("❌ Invalid credentials!")
            return False
    
    def view_consumption_data(self):
        """View consumption data for logged-in user from MySQL"""
        if not self.users_stack:
            print("❌ Please login first!")
            return
        
        current_user = self.users_stack[-1]
        cursor = self.db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username = %s", (current_user,))
        user_data = cursor.fetchall()
        
        if user_data:
            print(f"\n--- Consumption Data for {current_user} ---")
            for user in user_data:
                print(f"User ID: {user['id']}")
                print(f"Utility Type: {user['utility_type'].title()}")
                print(f"Consumption: {user['consumption']} units")
                print(f"Bill Amount: ${user['bill_amount']:.2f}")
                print(f"Account Created: {user['date_created']}")
        else:
            print("❌ No data found!")
    
    def process_bills_queue(self):
        """Process bills using queue (FIFO) from MySQL"""
        cursor = self.db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM bills_queue WHERE processed = FALSE ORDER BY date_added")
        pending_bills = cursor.fetchall()
        
        if not pending_bills:
            print("✅ No pending bills in queue!")
            return
        
        print(f"\nProcessing {len(pending_bills)} bills from MySQL queue...")
        
        for bill in pending_bills:
            print(f"✅ Processed bill for {bill['username']}: ${bill['bill_amount']:.2f}")
            
            # Mark as processed in MySQL
            update_cursor = self.db_connection.cursor()
            update_cursor.execute("UPDATE bills_queue SET processed = TRUE WHERE id = %s", (bill['id'],))
        
        self.db_connection.commit()
        print("🎉 All bills processed successfully!")
    
    def analyze_data_numpy_pandas(self):
        """Data analysis using NumPy and Pandas with MySQL data"""
        # Get data from MySQL
        cursor = self.db_connection.cursor()
        cursor.execute("SELECT consumption, bill_amount FROM users")
        data = cursor.fetchall()
        
        if not data:
            print("❌ No data available for analysis!")
            return
        
        # Convert to lists for analysis
        consumption_list = [row[0] for row in data]
        bill_list = [row[1] for row in data]
        
        print("\n--- Data Analysis (From MySQL) ---")
        
        # Using Pandas DataFrame
        df = pd.DataFrame(data, columns=['consumption', 'bill_amount'])
        print(f"\n📊 Pandas Analysis:")
        print(f"Total Users: {len(df)}")
        print(f"Average Consumption: {df['consumption'].mean():.2f} units")
        print(f"Total Revenue: ${df['bill_amount'].sum():.2f}")
        
        # Using NumPy for calculations
        print(f"\n🔢 NumPy Analysis:")
        consumption_array = np.array(consumption_list)
        bill_array = np.array(bill_list)
        print(f"Max Consumption: {np.max(consumption_array)} units")
        print(f"Min Consumption: {np.min(consumption_array)} units")
        print(f"Max Bill Amount: ${np.max(bill_array):.2f}")
        print(f"Min Bill Amount: ${np.min(bill_array):.2f}")
        
        # Bubble sort demonstration with MySQL data
        print(f"\n🔄 Bubble Sort Analysis:")
        cursor.execute("SELECT username, consumption, bill_amount FROM users")
        users_data = cursor.fetchall()
        users_list = [{'username': row[0], 'consumption': row[1], 'bill_amount': row[2]} for row in users_data]
        
        if users_list:
            sorted_users = self.bubble_sort_users(users_list.copy())
            print("🏆 Top 3 users with lowest consumption:")
            for user in sorted_users[:3]:
                print(f"  👤 {user['username']}: {user['consumption']} units - ${user['bill_amount']:.2f}")
    
    def update_user_data(self):
        """Update user consumption data in MySQL"""
        if not self.users_stack:
            print("❌ Please login first!")
            return
        
        username = self.users_stack[-1]
        new_consumption = float(input("Enter new consumption units: "))
        
        cursor = self.db_connection.cursor()
        cursor.execute("SELECT utility_type FROM users WHERE username = %s", (username,))
        result = cursor.fetchone()
        
        if result:
            utility_type = result[0]
            new_bill = new_consumption * self.calculate_rate(utility_type)
            
            try:
                # Update MySQL
                cursor.execute("""
                    UPDATE users SET consumption = %s, bill_amount = %s WHERE username = %s
                """, (new_consumption, new_bill, username))
                
                # Update bills queue
                cursor.execute("""
                    INSERT INTO bills_queue (username, utility_type, consumption, bill_amount)
                    VALUES (%s, %s, %s, %s)
                """, (username, utility_type, new_consumption, new_bill))
                
                self.db_connection.commit()
                
                print("✅ Data updated successfully in MySQL!")
                print(f"💰 New bill amount: ${new_bill:.2f}")
                
            except mysql.connector.Error as err:
                print(f"❌ Update failed: {err}")
                self.db_connection.rollback()
        else:
            print("❌ User not found!")
    
    def delete_user(self):
        """Delete user account from MySQL"""
        username = input("Enter username to delete: ")
        password = input("Enter password for verification: ")
        
        cursor = self.db_connection.cursor()
        cursor.execute("SELECT id FROM users WHERE username = %s AND password = %s", (username, password))
        
        if cursor.fetchone():
            try:
                # Delete from MySQL
                cursor.execute("DELETE FROM users WHERE username = %s", (username,))
                cursor.execute("DELETE FROM bills_queue WHERE username = %s", (username,))
                self.db_connection.commit()
                
                # Remove from stack
                if username in self.users_stack:
                    self.users_stack.remove(username)
                
                print("✅ User deleted successfully from MySQL!")
                
            except mysql.connector.Error as err:
                print(f"❌ Delete failed: {err}")
                self.db_connection.rollback()
        else:
            print("❌ Invalid username or password!")
    
    def show_all_users(self):
        """Display all users from MySQL"""
        cursor = self.db_connection.cursor(dictionary=True)
        cursor.execute("SELECT id, username, utility_type, consumption, bill_amount, date_created FROM users")
        users = cursor.fetchall()
        
        if not users:
            print("❌ No users registered yet!")
            return
        
        print("\n--- All Registered Users (From MySQL) ---")
        print(f"{'ID':<5} {'Username':<15} {'Utility':<12} {'Consumption':<12} {'Bill Amount':<12} {'Date Created'}")
        print("-" * 80)
        for user in users:
            print(f"{user['id']:<5} {user['username']:<15} {user['utility_type']:<12} {user['consumption']:<12} ${user['bill_amount']:<11.2f} {user['date_created']}")
    
    def backup_to_csv(self):
        """Backup MySQL data to CSV"""
        cursor = self.db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users")
        users = cursor.fetchall()
        
        with open(self.csv_file, 'w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(['id', 'username', 'password', 'utility_type', 'consumption', 'bill_amount', 'date_created'])
            
            for user in users:
                writer.writerow([
                    user['id'], user['username'], user['password'],
                    user['utility_type'], user['consumption'],
                    user['bill_amount'], user['date_created']
                ])
        
        print(f"✅ Data backed up to {self.csv_file}")
    
    def show_menu(self):
        """Main menu interface"""
        while True:
            print("\n" + "="*60)
            print("              UTILITY CONSUMPTION PORTAL (MySQL)")
            print("="*60)
            print("1. Register New User")
            print("2. Login")
            print("3. View My Consumption")
            print("4. Update My Data")
            print("5. Process Bills Queue")
            print("6. Data Analysis")
            print("7. Delete User")
            print("8. Show All Users")
            print("9. Backup to CSV")
            print("10. Logout")
            print("11. Exit")
            print("="*60)
            
            choice = input("Enter your choice (1-11): ")
            
            menu_options = {
                '1': self.register_user,
                '2': self.login_user,
                '3': self.view_consumption_data,
                '4': self.update_user_data,
                '5': self.process_bills_queue,
                '6': self.analyze_data_numpy_pandas,
                '7': self.delete_user,
                '8': self.show_all_users,
                '9': self.backup_to_csv,
                '10': lambda: print(f"👋 Logged out {self.users_stack.pop()}") if self.users_stack else print("❌ No user logged in!"),
                '11': lambda: (print("🎉 Thank you for using Utility Portal!"), self.db_connection.close(), exit())
            }
            
            if choice in menu_options:
                menu_options[choice]()
            else:
                print("❌ Invalid choice! Please try again.")

if __name__ == "__main__":
    portal = UtilityPortal()
    portal.show_menu()