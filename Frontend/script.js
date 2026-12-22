const API_URL = "http://35.177.136.211:30001/api";

// =====================================
// COMMON HELPER
// =====================================

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

function getToken() {
    return localStorage.getItem("token");
}

async function getResponseData(response) {
    return await response.json().catch(() => ({}));
}

// =====================================
// LOAD JOBS
// =====================================

async function loadJobs() {
    const container = document.getElementById("jobsContainer");

    if (!container) return;

    container.textContent = "Loading jobs...";

    try {
        const search = document.getElementById("searchInput")?.value || "";
        const location = document.getElementById("locationInput")?.value || "";
        const jobType = document.getElementById("jobTypeFilter")?.value || "";

        const params = new URLSearchParams({
            search,
            location,
            job_type: jobType
        });

        const response = await fetch(`${API_URL}/jobs?${params}`);

        const jobs = await getResponseData(response);

        if (!response.ok) {
            throw new Error(jobs.message || "Unable to fetch jobs");
        }

        if (!Array.isArray(jobs) || jobs.length === 0) {
            container.textContent = "No jobs found.";
            return;
        }

        container.innerHTML = "";

        jobs.forEach(job => {
            const card = document.createElement("div");
            card.className = "job-card";

            const title = document.createElement("h3");
            title.textContent = job.title || "Untitled Job";

            const company = document.createElement("h4");
            company.className = "company";
            company.textContent = job.company || "Company not available";

            const details = document.createElement("p");
            details.className = "job-info";
            details.textContent =
                `Location: ${job.location || "Not specified"} | Salary: ${job.salary || "Not disclosed"}`;

            const type = document.createElement("span");
            type.className = "job-type";
            type.textContent = job.job_type || "Not specified";

            const description = document.createElement("p");
            description.className = "job-description";
            description.textContent =
                job.description || "No description available.";

            const actions = document.createElement("div");
            actions.className = "job-actions";

            const viewButton = document.createElement("button");
            viewButton.className = "view-details-btn";
            viewButton.textContent = "View Details";
            viewButton.addEventListener("click", () => viewJob(job));

            const applyButton = document.createElement("button");
            applyButton.className = "apply-btn";
            applyButton.textContent = "Apply Now";
            applyButton.addEventListener("click", () => applyJob(job.id));

            actions.append(viewButton, applyButton);

            card.append(
                title,
                company,
                details,
                type,
                description,
                actions
            );

            container.appendChild(card);
        });

    } catch (error) {
        console.error("Job Loading Error:", error);
        container.textContent = error.message;
    }
}

function searchJobs() {
    loadJobs();
}

// =====================================
// VIEW JOB DETAILS
// =====================================

function viewJob(job) {
    alert(
        `Job Details\n\n` +
        `Title: ${job.title}\n` +
        `Company: ${job.company}\n` +
        `Location: ${job.location || "Not specified"}\n` +
        `Salary: ${job.salary || "Not disclosed"}\n` +
        `Job Type: ${job.job_type}\n\n` +
        `Description: ${job.description || "Not available"}`
    );
}

// =====================================
// APPLY FOR JOB
// =====================================

async function applyJob(jobId) {

    const token = getToken();

    if (!token) {
        alert("Please login first!");
        return;
    }

    if (!jobId) {
        alert("Job ID is missing. Please refresh the page and try again.");
        return;
    }

    const fileInput = document.createElement("input");

    fileInput.type = "file";
    fileInput.accept = ".pdf,.doc,.docx";

    fileInput.onchange = async () => {

        const resume = fileInput.files[0];

        if (!resume) return;

        const allowedExtensions = ["pdf", "doc", "docx"];
        const extension = resume.name.split(".").pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            alert("Please select a PDF, DOC or DOCX resume.");
            return;
        }

        const formData = new FormData();

        formData.append("job_id", String(jobId));
        formData.append("resume", resume);

        try {

            const response = await fetch(`${API_URL}/apply`, {
                method: "POST",
                headers: {
                    "Authorization": `Bearer ${token}`
                },
                body: formData
            });

            const result = await getResponseData(response);

            if (!response.ok) {
                throw new Error(result.message || "Application failed");
            }

            alert(result.message || "Application submitted successfully!");

            loadMyApplications();

        } catch (error) {

            console.error("Apply Error:", error);
            alert(error.message);

        }
    };

    fileInput.click();
}

// =====================================
// REGISTER
// =====================================

async function registerUser(event) {
    event.preventDefault();

    const name = document.getElementById("registerName")?.value.trim();
    const email = document.getElementById("registerEmail")?.value.trim();
    const password = document.getElementById("registerPassword")?.value;

    if (!name || !email || !password) {
        alert("Please fill all registration details.");
        return;
    }
try {
    const formData = new FormData();

    formData.append("name", name);
    formData.append("email", email);
    formData.append("password", password);

    const resume = document.getElementById("registerResume")?.files[0];

    if (resume) {
        formData.append("resume", resume);
    }

    const response = await fetch(`${API_URL}/register`, {
        method: "POST",
        body: formData
    });

    const result = await getResponseData(response);

    if (!response.ok) {
        throw new Error(result.message || "Registration failed");
    }

    alert(result.message || "Registration successful!");

} catch (error) {
    console.error("Register Error:", error);
    alert(error.message);
}};
    

// =====================================
// LOGIN
// =====================================

async function loginUser(event) {
    event.preventDefault();

    const email = document.getElementById("loginEmail")?.value.trim();
    const password = document.getElementById("loginPassword")?.value;

    if (!email || !password) {
        alert("Enter email and password.");
        return;
    }

    try {
        const response = await fetch(`${API_URL}/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ email, password })
        });

        const result = await getResponseData(response);

        if (!response.ok) {
            throw new Error(result.message || "Login failed");
        }

        localStorage.setItem("token", result.token);
        localStorage.setItem("user", JSON.stringify(result.user));

        alert("Login successful!");

        closeAuth();
        checkAdminAccess();
        loadJobs();

    } catch (error) {
        console.error("Login Error:", error);
        alert(error.message);
    }
}

// =====================================
// ADMIN ACCESS CHECK
// =====================================

function checkAdminAccess() {
    const userData = localStorage.getItem("user");

    const adminDashboard = document.getElementById("adminDashboard");
    const adminNavLink = document.getElementById("adminNavLink");

    if (!userData) {
        if (adminDashboard) adminDashboard.hidden = true;
        if (adminNavLink) adminNavLink.hidden = true;
        return;
    }

    let user;

    try {
        user = JSON.parse(userData);
    } catch (error) {
        console.error("Invalid user data:", error);
        localStorage.removeItem("user");
        localStorage.removeItem("token");
        return;
    }

    const isAdmin = user.role === "admin";

    if (adminDashboard) {
        adminDashboard.hidden = !isAdmin;
    }

    if (adminNavLink) {
        adminNavLink.hidden = !isAdmin;
    }

    if (isAdmin) {
        loadAdminApplications();
        loadAdminJobs();
        loadAdminStats();
    }
}

// =====================================
// MY APPLICATIONS
// =====================================

async function loadMyApplications() {
    const container = document.getElementById("myApplicationsContainer");

    if (!container) return;

    const token = getToken();

    if (!token) {
        container.textContent = "Please login to view your applications.";
        return;
    }

    container.textContent = "Loading applications...";

    try {
        const response = await fetch(`${API_URL}/my-applications`, {
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const data = await getResponseData(response);

        if (!response.ok) {
            throw new Error(data.message || "Unable to load applications");
        }

        if (!Array.isArray(data) || data.length === 0) {
            container.textContent = "You have not applied for any jobs yet.";
            return;
        }

        container.innerHTML = "";

        data.forEach(application => {
            const card = document.createElement("div");
            card.className = "application-card";

            const title = document.createElement("h3");
            title.textContent = application.title || "Job";

            const company = document.createElement("p");
            company.textContent = `Company: ${application.company || "N/A"}`;

            const location = document.createElement("p");
            location.textContent = `Location: ${application.location || "N/A"}`;

            const statusRow = document.createElement("div");
            statusRow.className = "application-status";

            const statusLabel = document.createElement("span");
            statusLabel.textContent = "Application Status";

            const statusBadge = document.createElement("span");
            const status = application.status || "Pending";

            statusBadge.textContent = status;
            statusBadge.className =
                "status-badge status-" +
                status.toLowerCase().replace(/[^a-z0-9]+/g, "-");

            statusRow.append(statusLabel, statusBadge);

            card.append(title, company, location, statusRow);
            container.appendChild(card);
        });

    } catch (error) {
        console.error("My Applications Error:", error);
        container.textContent = error.message;
    }
}

// =====================================
// ADMIN - LOAD ALL APPLICATIONS
// =====================================

async function loadAdminApplications() {
    const container = document.getElementById("adminApplications");

    if (!container) {
        console.error("adminApplications element not found in HTML");
        return;
    }

    const token = getToken();

    if (!token) {
        container.textContent = "Please login first.";
        return;
    }

    container.textContent = "Loading applications...";

    try {
        // IMPORTANT: Use backticks for API_URL
        const response = await fetch(`${API_URL}/admin/applications`, {
            method: "GET",
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const applications = await getResponseData(response);

        if (!response.ok) {
            throw new Error(
                applications.message || "Failed to load applications"
            );
        }

        if (!Array.isArray(applications) || applications.length === 0) {
            container.textContent = "No applications found.";
            return;
        }

        container.innerHTML = "<h3>All Job Applications</h3>";

        applications.forEach(app => {
            const card = document.createElement("div");
            card.className = "application-card";

            const name = document.createElement("h4");
            name.textContent = app.candidate_name || "Unknown Candidate";

            const email = document.createElement("p");
            email.textContent = `Email: ${app.candidate_email || "N/A"}`;

            const job = document.createElement("p");
            job.textContent = `Job: ${app.job_title || "N/A"}`;

            const company = document.createElement("p");
            company.textContent = `Company: ${app.company || "N/A"}`;

            const statusText = document.createElement("p");
            statusText.textContent = `Current Status: ${app.status || "Pending"}`;

            const select = document.createElement("select");
            select.id = `status-${app.id}`;

            const statuses = [
                "Pending",
                "Shortlisted",
                "Interview Scheduled",
                "Selected",
                "Rejected"
            ];

            statuses.forEach(status => {
                const option = document.createElement("option");
                option.value = status;
                option.textContent = status;
                select.appendChild(option);
            });

            const currentStatus = statuses.find(
                status => status.toLowerCase() ===
                String(app.status || "Pending").toLowerCase()
            );

            select.value = currentStatus || "Pending";

            const button = document.createElement("button");
            button.textContent = "Update Status";

            button.addEventListener("click", () => {
                updateApplicationStatus(app.id);
            });

            card.append(
                name,
                email,
                job,
                company,
                statusText,
                select,
                button
            );

            container.appendChild(card);
        });

    } catch (error) {
        console.error("Admin Applications Error:", error);
        container.textContent = error.message;
    }
}

async function loadAdminJobs() {
    const token = localStorage.getItem("token");
    const container = document.getElementById("adminJobsContainer");

    if (!token || !container) return;

    try {
        const response = await fetch(`${API_URL}/admin/jobs`, {
            method: "GET",
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const data = await getResponseData(response);

        if (!response.ok) {
            throw new Error(data.message || "Failed to load jobs");
        }

        const jobs = data.jobs || [];

        if (jobs.length === 0) {
            container.innerHTML = "No jobs available.";
            return;
        }

        container.innerHTML = jobs.map(job =>
    `<div class="admin-job-card">
        <h3>${job.title}</h3>
        <p>Company: ${job.company}</p>
        <p>Location: ${job.location}</p>
        <p>Salary: ${job.salary}</p>
        <p>Job Type: ${job.job_type}</p>

        <button onclick="deleteJob(${job.id})">
            Delete Job
        </button>
    </div>`
).join("");


    } catch (error) {
        console.error("Admin Jobs Error:", error);
        container.innerHTML = "Failed to load jobs.";
    }
}
async function deleteJob(jobId) {
    const confirmDelete = confirm("Are you sure you want to delete this job?");

    if (!confirmDelete) return;

    const token = localStorage.getItem("token");

    try {
        const response = await fetch(`${API_URL}/admin/jobs/${jobId}`, {
            method: "DELETE",
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const data = await getResponseData(response);

        if (!response.ok) {
            throw new Error(data.message || "Failed to delete job");
        }

        alert("Job deleted successfully!");

        loadAdminJobs();
        loadJobs();
        loadAdminStats();

    } catch (error) {
        console.error("Delete Job Error:", error);
        alert(error.message);
    }
}


async function loadAdminStats() {
    const token = localStorage.getItem("token");

    try {
        const response = await fetch(`${API_URL}/admin/stats`, {
            method: "GET",
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const data = await getResponseData(response);

        if (!response.ok) {
            throw new Error(data.message || "Failed to load statistics");
        }

        document.getElementById("totalJobs").textContent =
            data.total_jobs;

        document.getElementById("totalApplications").textContent =
            data.total_applications;

        document.getElementById("pendingApplications").textContent =
            data.pending_applications;

    } catch (error) {
        console.error("Dashboard Stats Error:", error);
    }
}

// =====================================
// ADMIN - UPDATE APPLICATION STATUS
// =====================================

async function updateApplicationStatus(applicationId) {
    const token = getToken();

    const select = document.getElementById(`status-${applicationId}`);

    if (!token || !select) {
        alert("Please login or select a valid application.");
        return;
    }

    try {
        const response = await fetch(
            `${API_URL}/admin/applications/${applicationId}/status`,
            {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`
                },
                body: JSON.stringify({
                    status: select.value
                })
            }
        );

        const result = await getResponseData(response);

        if (!response.ok) {
            throw new Error(result.message || "Status update failed");
        }

        alert(result.message || "Application status updated successfully!");

        loadAdminApplications();

    } catch (error) {
        console.error("Status Update Error:", error);
        alert(error.message);
    }
}

// =====================================
// ADMIN - ADD NEW JOB
// =====================================

async function addJob(event) {
    event.preventDefault();

    const token = getToken();

    if (!token) {
        alert("Please login first.");
        return;
    }

    const jobData = {
        title: document.getElementById("jobTitle")?.value.trim() || "",
        company: document.getElementById("jobCompany")?.value.trim() || "",
        location: document.getElementById("jobLocation")?.value.trim() || "",
        salary: document.getElementById("jobSalary")?.value.trim() || "",
        job_type: document.getElementById("jobType")?.value || "Full Time",
        description: document.getElementById("jobDescription")?.value.trim() || ""
    };

    if (!jobData.title || !jobData.company) {
        alert("Job title and company name are required.");
        return;
    }

    try {
        const response = await fetch(`${API_URL}/admin/jobs`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify(jobData)
        });

        const result = await getResponseData(response);

        if (!response.ok) {
            throw new Error(result.message || "Failed to add job");
        }

        alert(result.message || "Job added successfully!");

        document.getElementById("addJobForm")?.reset();

        loadJobs();
        loadAdminJobs();

    } catch (error) {
        console.error("Add Job Error:", error);
        alert(error.message);
    }
}

// =====================================
// AUTH MODAL
// =====================================

function showAuth(type) {
    const modal = document.getElementById("authModal");

    if (!modal) return;

    modal.style.display = "flex";

    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");
    const title = document.getElementById("authTitle");

    if (loginForm) {
        loginForm.style.display = type === "login" ? "block" : "none";
    }

    if (registerForm) {
        registerForm.style.display = type === "register" ? "block" : "none";
    }

    if (title) {
        title.textContent = type === "login"
            ? "Login to CareerConnect"
            : "Create Account";
    }
}

function closeAuth() {
    const modal = document.getElementById("authModal");

    if (modal) {
        modal.style.display = "none";
    }
}

// =====================================
// PAGE LOAD
// =====================================

document.addEventListener("DOMContentLoaded", () => {

     
    checkAdminAccess();

     
    loadJobs();

    // Search events
    document.getElementById("searchInput")
        ?.addEventListener("keydown", event => {
            if (event.key === "Enter") {
                searchJobs();
            }
        });

    document.getElementById("locationInput")
        ?.addEventListener("keydown", event => {
            if (event.key === "Enter") {
                searchJobs();
            }
        });

    document.getElementById("jobTypeFilter")
        ?.addEventListener("change", searchJobs);

    // Add job form
    document.getElementById("addJobForm")
        ?.addEventListener("submit", addJob);

});
