const API_URL = 'http://localhost:5000/api';

// Check if user is already logged in - if yes, redirect to dashboard
// If not, they should be on home page first
const token = localStorage.getItem('token');
const user = JSON.parse(localStorage.getItem('user') || 'null');

// Only auto-redirect if they're trying to access login page while logged in
if (token && user && window.location.pathname.includes('index.html')) {
    // Redirect to appropriate dashboard based on role
    if (user.role === 'Admin') window.location.href = 'admin.html';
    else if (user.role === 'Instructor') window.location.href = 'instructor.html';
    else if (user.role === 'Student') window.location.href = 'student.html';
}
// DOM Elements
const loginForm = document.getElementById('loginFormElement');
const signupForm = document.getElementById('signupFormElement');
const showSignup = document.getElementById('showSignup');
const showLogin = document.getElementById('showLogin');
const container = document.querySelector('.container');

// Toggle between login and signup
if (showSignup) {
    showSignup.addEventListener('click', (e) => {
        e.preventDefault();
        document.getElementById('loginForm').style.display = 'none';
        document.getElementById('signupForm').style.display = 'flex';
        if (container) container.classList.add('active');
    });
}

if (showLogin) {
    showLogin.addEventListener('click', (e) => {
        e.preventDefault();
        document.getElementById('signupForm').style.display = 'none';
        document.getElementById('loginForm').style.display = 'flex';
        if (container) container.classList.remove('active');
    });
}

// Login handler
if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('loginUsername').value;
        const password = document.getElementById('loginPassword').value;
        
        try {
            const response = await fetch(`${API_URL}/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                localStorage.setItem('token', data.token);
                localStorage.setItem('user', JSON.stringify(data.user));
                showNotification('Login successful! Redirecting...', 'success');
                setTimeout(() => {
                    if (data.user.role === 'Admin') window.location.href = 'admin.html';
                    else if (data.user.role === 'Instructor') window.location.href = 'instructor.html';
                    else window.location.href = 'student.html';
                }, 1000);
            } else {
                showNotification(data.message || 'Login failed', 'error');
            }
        } catch (error) {
            showNotification('Cannot connect to server. Is backend running?', 'error');
        }
    });
}

// Signup handler
if (signupForm) {
    signupForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const fullName = document.getElementById('signupFullName').value;
        const username = document.getElementById('signupUsername').value;
        const email = document.getElementById('signupEmail').value;
        const password = document.getElementById('signupPassword').value;
        const role = document.getElementById('signupRole').value;
        
        if (password.length < 8) {
            showNotification('Password must be at least 8 characters!', 'error');
            return;
        }
        
        try {
            const response = await fetch(`${API_URL}/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ full_name: fullName, username, email, password, role })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                showNotification('Registration successful! Logging you in...', 'success');
                // Auto login after registration
                localStorage.setItem('token', data.token);
                localStorage.setItem('user', JSON.stringify(data.user));
                setTimeout(() => {
                    if (data.user.role === 'Admin') window.location.href = 'admin.html';
                    else if (data.user.role === 'Instructor') window.location.href = 'instructor.html';
                    else window.location.href = 'student.html';
                }, 1500);
            } else {
                showNotification(data.message || 'Registration failed', 'error');
            }
        } catch (error) {
            showNotification('Cannot connect to server. Is backend running?', 'error');
        }
    });
}

function showNotification(message, type) {
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.textContent = message;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 15px 25px;
        background: ${type === 'success' ? '#4ecdc4' : '#ff6b6b'};
        color: white;
        border-radius: 10px;
        z-index: 1000;
        animation: slideIn 0.3s ease;
    `;
    document.body.appendChild(notification);
    setTimeout(() => notification.remove(), 3000);
}

// Add style for notifications
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
`;
document.head.appendChild(style);