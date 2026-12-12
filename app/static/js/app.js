/**
 * CareerPilot AI - Simple UI Interactions & Loading States
 */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Public Responsive Navbar Toggle
  const publicNavToggle = document.getElementById("publicNavToggle");
  const publicNavLinks = document.getElementById("publicNavLinks");
  if (publicNavToggle && publicNavLinks) {
    publicNavToggle.addEventListener("click", () => {
      const isOpen = publicNavLinks.classList.toggle("open");
      publicNavToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });

    publicNavLinks.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        publicNavLinks.classList.remove("open");
        publicNavToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // 2. Mobile Sidebar Drawer Toggle + Backdrop
  const mobileToggle = document.getElementById("mobileToggle");
  const sidebar = document.getElementById("sidebar");
  const sidebarBackdrop = document.getElementById("sidebarBackdrop");
  const sidebarCloseBtn = document.getElementById("sidebarCloseBtn");

  function setSidebarOpen(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("mobile-open", open);
    if (sidebarBackdrop) sidebarBackdrop.classList.toggle("show", open);
    if (mobileToggle) mobileToggle.setAttribute("aria-expanded", open ? "true" : "false");
  }

  if (mobileToggle && sidebar) {
    mobileToggle.addEventListener("click", (e) => {
      e.stopPropagation();
      setSidebarOpen(!sidebar.classList.contains("mobile-open"));
    });

    if (sidebarBackdrop) {
      sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false));
    }
    if (sidebarCloseBtn) {
      sidebarCloseBtn.addEventListener("click", () => setSidebarOpen(false));
    }
    sidebar.querySelectorAll(".nav-link").forEach((link) => {
      link.addEventListener("click", () => setSidebarOpen(false));
    });
  }

  // 4. Password Show / Hide Toggles
  document.querySelectorAll(".password-toggle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const parent = btn.closest(".password-input-group") || btn.parentElement;
      const input = parent.querySelector("input[type='password'], input[type='text']");
      if (input) {
        if (input.type === "password") {
          input.type = "text";
          btn.textContent = "Hide";
        } else {
          input.type = "password";
          btn.textContent = "Show";
        }
      }
    });
  });

  // 5. Loading indicator on AI form submissions
  document.querySelectorAll("form.ai-loading-form").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      const statusBox = form.querySelector(".ai-loading-status");
      if (btn) {
        btn.disabled = true;
        const loadingText = btn.getAttribute("data-loading-text") || "Working with AI...";
        btn.textContent = loadingText;
      }
      if (statusBox) {
        statusBox.style.display = "block";
      }
    });
  });

  // 6. Drag & Drop PDF Resume Upload Zone (2 MB Limit)
  const dropzone = document.getElementById("resumeDropzone");
  const fileInput = document.getElementById("resumeFile");
  const filePreview = document.getElementById("filePreview");
  const uploadForm = document.getElementById("resumeUploadForm");
  const submitBtn = document.getElementById("resumeSubmitBtn");
  const loadingIndicator = document.getElementById("uploadLoadingState");

  if (dropzone && fileInput) {
    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        fileInput.files = e.dataTransfer.files;
        updateFilePreview(fileInput.files[0]);
      }
    });

    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files.length > 0) {
        updateFilePreview(fileInput.files[0]);
      }
    });

    function updateFilePreview(file) {
      if (!file) return;
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        alert("Please select a valid PDF file.");
        fileInput.value = "";
        return;
      }
      if (file.size > 2 * 1024 * 1024) {
        alert("File size exceeds the 2 MB limit.");
        fileInput.value = "";
        return;
      }
      if (filePreview) {
        filePreview.textContent = "";
        const pill = document.createElement("div");
        pill.style.cssText = "margin-top: 12px; padding: 8px 14px; background: #e6eeeb; border: 1px solid #cdd9d4; border-radius: 8px; display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: #17221f;";
        const nameSpan = document.createElement("strong");
        nameSpan.textContent = file.name;
        const sizeSpan = document.createElement("span");
        sizeSpan.style.color = "#4b5954";
        sizeSpan.textContent = `(${(file.size / (1024 * 1024)).toFixed(2)} MB)`;
        pill.appendChild(nameSpan);
        pill.appendChild(sizeSpan);
        filePreview.appendChild(pill);
      }
    }

    if (uploadForm && submitBtn) {
      uploadForm.addEventListener("submit", () => {
        submitBtn.disabled = true;
        submitBtn.textContent = "Analyzing Resume...";
        if (loadingIndicator) {
          loadingIndicator.style.display = "block";
        }
      });
    }
  }

  // 7. ATS Radial Gauge Progress
  document.querySelectorAll(".radial-progress").forEach((circle) => {
    const score = parseInt(circle.getAttribute("data-score") || "0", 10);
    const circumference = 440;
    const offset = circumference - (score / 100) * circumference;
    circle.style.strokeDashoffset = offset;
  });

  // 8. Interview Question Accordion & Practice Toggle
  document.querySelectorAll(".interview-question-header").forEach((header) => {
    header.addEventListener("click", () => {
      const body = header.nextElementSibling;
      if (body) {
        body.classList.toggle("open");
      }
    });
  });

  document.querySelectorAll(".practice-toggle-check").forEach((checkbox) => {
    checkbox.addEventListener("change", async () => {
      const sessionId = checkbox.getAttribute("data-session");
      const qIndex = checkbox.getAttribute("data-index");
      const csrfToken = document.querySelector('input[name="csrf_token"]')?.value || "";

      try {
        const res = await fetch(`/interview/toggle/${sessionId}/${qIndex}`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
          }
        });
        const data = await res.json();
        if (data.success) {
          const counter = document.getElementById("practiceCounter");
          if (counter && data.practiced) {
            counter.textContent = data.practiced.length;
          }
        }
      } catch (err) {
        console.error("Failed to toggle practice question:", err);
      }
    });
  });

  // 9. Learning Roadmap Stage Checkbox Toggle
  document.querySelectorAll(".roadmap-step-check").forEach((box) => {
    box.addEventListener("change", async () => {
      const roadmapId = box.getAttribute("data-roadmap");
      const stepIndex = box.getAttribute("data-step");
      const csrfToken = document.querySelector('input[name="csrf_token"]')?.value || "";

      try {
        const res = await fetch(`/roadmap/toggle/${roadmapId}/${stepIndex}`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
          }
        });
        const data = await res.json();
        if (data.success) {
          const progressBar = document.getElementById("roadmapProgressBar");
          const progressPercent = document.getElementById("roadmapProgressPercent");
          if (progressBar) progressBar.style.width = `${data.progress}%`;
          if (progressPercent) progressPercent.textContent = `${data.progress}%`;

          const stepItem = box.closest(".timeline-step");
          if (stepItem) {
            if (box.checked) {
              stepItem.classList.add("completed");
            } else {
              stepItem.classList.remove("completed");
            }
          }
        }
      } catch (err) {
        console.error("Failed to toggle roadmap stage:", err);
      }
    });
  });
});
