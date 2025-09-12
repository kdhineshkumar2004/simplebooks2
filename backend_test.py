import requests
import sys
import json
import time
from datetime import datetime
import io

class SimpleBooksTester:
    def __init__(self, base_url="https://easypdf-3.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.session = requests.Session()
        self.tests_run = 0
        self.tests_passed = 0
        self.user_email = f"test_user_{datetime.now().strftime('%H%M%S')}@test.com"
        self.user_password = "TestPass123!"
        self.book_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        
        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = self.session.get(url)
            elif method == 'POST':
                if files:
                    response = self.session.post(url, data=data, files=files)
                else:
                    response = self.session.post(url, json=data)
            elif method == 'PUT':
                response = self.session.put(url, json=data)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                except:
                    print(f"   Response: {response.text[:200]}...")
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:500]}")

            return success, response.json() if response.text and response.text.strip() else {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_signup(self):
        """Test user signup"""
        success, response = self.run_test(
            "User Signup",
            "POST",
            "auth/signup",
            200,
            data={"email": self.user_email, "password": self.user_password}
        )
        return success

    def test_login(self):
        """Test user login"""
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data={"email": self.user_email, "password": self.user_password}
        )
        return success

    def test_get_me(self):
        """Test get current user"""
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )
        return success

    def test_upload_book(self):
        """Test PDF upload"""
        # Create a simple test PDF content (this is a minimal PDF structure)
        pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj

4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
72 720 Td
(Hello World) Tj
ET
endstream
endobj

xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000206 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
299
%%EOF"""
        
        files = {'file': ('test_book.pdf', pdf_content, 'application/pdf')}
        
        success, response = self.run_test(
            "Upload PDF Book",
            "POST",
            "books/upload",
            200,
            files=files
        )
        
        if success and 'id' in response:
            self.book_id = response['id']
            print(f"   Book ID: {self.book_id}")
        
        return success

    def test_get_books(self):
        """Test get user's books"""
        success, response = self.run_test(
            "Get User Books",
            "GET",
            "books",
            200
        )
        return success

    def test_get_book(self):
        """Test get specific book"""
        if not self.book_id:
            print("❌ Skipping - No book ID available")
            return False
            
        success, response = self.run_test(
            "Get Specific Book",
            "GET",
            f"books/{self.book_id}",
            200
        )
        return success

    def test_get_page(self):
        """Test get page content"""
        if not self.book_id:
            print("❌ Skipping - No book ID available")
            return False
            
        success, response = self.run_test(
            "Get Page Content",
            "GET",
            f"books/{self.book_id}/pages/1",
            200
        )
        return success

    def test_simplify_page(self):
        """Test page simplification with Gemini"""
        if not self.book_id:
            print("❌ Skipping - No book ID available")
            return False
            
        print("⏳ This test may take 10-15 seconds due to Gemini API call...")
        success, response = self.run_test(
            "Simplify Page with Gemini",
            "POST",
            f"books/{self.book_id}/pages/1/simplify",
            200
        )
        
        if success and 'simplified_text' in response:
            print(f"   Simplified text preview: {response['simplified_text'][:100]}...")
        
        return success

    def test_update_progress(self):
        """Test progress update"""
        if not self.book_id:
            print("❌ Skipping - No book ID available")
            return False
            
        success, response = self.run_test(
            "Update Reading Progress",
            "PUT",
            f"books/{self.book_id}/progress?page_number=1",
            200
        )
        return success

    def test_get_progress(self):
        """Test get progress"""
        if not self.book_id:
            print("❌ Skipping - No book ID available")
            return False
            
        success, response = self.run_test(
            "Get Reading Progress",
            "GET",
            f"books/{self.book_id}/progress",
            200
        )
        return success

    def test_logout(self):
        """Test user logout"""
        success, response = self.run_test(
            "User Logout",
            "POST",
            "auth/logout",
            200
        )
        return success

def main():
    print("🚀 Starting SimpleBooks API Tests")
    print("=" * 50)
    
    tester = SimpleBooksTester()
    
    # Test authentication flow
    print("\n📝 AUTHENTICATION TESTS")
    print("-" * 30)
    
    if not tester.test_signup():
        print("❌ Signup failed, stopping tests")
        return 1
    
    if not tester.test_login():
        print("❌ Login failed, stopping tests")
        return 1
    
    if not tester.test_get_me():
        print("❌ Get current user failed")
    
    # Test book management
    print("\n📚 BOOK MANAGEMENT TESTS")
    print("-" * 30)
    
    if not tester.test_upload_book():
        print("❌ Book upload failed, skipping book-related tests")
    else:
        tester.test_get_books()
        tester.test_get_book()
        tester.test_get_page()
        
        # Test AI simplification (this might take time)
        print("\n🤖 AI SIMPLIFICATION TEST")
        print("-" * 30)
        tester.test_simplify_page()
        
        # Test progress tracking
        print("\n📊 PROGRESS TRACKING TESTS")
        print("-" * 30)
        tester.test_update_progress()
        tester.test_get_progress()
    
    # Test logout
    print("\n🚪 LOGOUT TEST")
    print("-" * 30)
    tester.test_logout()
    
    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 FINAL RESULTS")
    print(f"Tests passed: {tester.tests_passed}/{tester.tests_run}")
    print(f"Success rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())