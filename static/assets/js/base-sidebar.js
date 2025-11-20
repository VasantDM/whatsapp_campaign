const sidebar = document.getElementById("sidebar");
const content = document.getElementById("content");
const toggle = document.getElementById("toggleSidebar");

toggle.addEventListener("click", () => {
    // Desktop behavior
    if (window.innerWidth > 768) {
        sidebar.classList.toggle("collapsed");
        content.classList.toggle("expanded");
    }
    // Mobile behavior
    else {
        sidebar.classList.toggle("mobile-open");
    }
});
