// ==========================================
// Airline Management System - Frontend Script
// ==========================================

// Debug message to confirm JS is loaded
console.log("✔ script.js loaded successfully");

// -------------------------------
// Show alerts for form submissions
// -------------------------------
function showSuccess(message) {
    alert("Success: " + message);
}

function showError(message) {
    alert("Error: " + message);
}

// -------------------------------
// Validate Flight Form (Add Flight)
// -------------------------------
function validateAddFlightForm() {
    const source = document.getElementById("source").value;
    const destination = document.getElementById("destination").value;

    if (source.toLowerCase() === destination.toLowerCase()) {
        alert("Source and Destination cannot be the same.");
        return false;
    }

    return true;
}

// -------------------------------
// Validate Ticket Booking Form
// -------------------------------
function validateBookingForm() {
    const age = document.getElementById("age").value;

    if (age < 1 || age > 120) {
        alert("Please enter a valid age.");
        return false;
    }

    return true;
}

// -------------------------------
// Toggle Dashboard Sections (optional future)
// -------------------------------
function toggleSection(sectionId) {
    const section = document.getElementById(sectionId);
    if (section.style.display === "none") {
        section.style.display = "block";
    } else {
        section.style.display = "none";
    }
}

// -------------------------------
// Logout confirmation
// -------------------------------
function confirmLogout() {
    return confirm("Are you sure you want to logout?");
}
