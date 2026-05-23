// API Configuration
const API_URL = 'http://localhost:5000/api';

// Check authentication on page load
const token = localStorage.getItem('token');
const user = JSON.parse(localStorage.getItem('user') || 'null');

// Redirect if already logged in (on login page)
if (window.location.pathname.includes('index.html') || window.location.pathname === '/' || window.location.pathname === '') {
    if (token && user) {
        if (user.role === 'Admin') window.location.href = 'admin.html';
        else if (user.role === 'Instructor') window.location.href = 'instructor.html';
        else window.location.href = 'student.html';
    }
}

// Helper function to show notifications
function showNotification(message, type) {
    const notification = document.createElement('div');
    notification.innerHTML = message;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 15px 25px;
        background: ${type === 'success' ? '#4ecdc4' : '#ff6b6b'};
        color: white;
        border-radius: 10px;
        z-index: 10000;
        animation: slideIn 0.3s ease;
        font-family: Arial, sans-serif;
        box-shadow: 0 5px 20px rgba(0,0,0,0.2);
    `;
    
    // Add animation style if not exists
    if (!document.querySelector('#notification-style')) {
        const style = document.createElement('style');
        style.id = 'notification-style';
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
        `;
        document.head.appendChild(style);
    }
    
    document.body.appendChild(notification);
    setTimeout(() => notification.remove(), 3000);
}

// Logout function
function logout() {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    showNotification('Logged out successfully!', 'success');
    setTimeout(() => {
        window.location.href = 'index.html';
    }, 1000);
}

// Export functions for use in other files
window.showNotification = showNotification;
window.logout = logout;
window.API_URL = API_URL;