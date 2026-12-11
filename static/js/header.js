// Header sidebar toggle logic
(function(){
  document.addEventListener("DOMContentLoaded", function() {
    const userMenu = document.querySelector('.user-menu');
    const sidebar = document.getElementById('userSidebar');
    const overlay = document.getElementById('sidebarOverlay');

    if (!userMenu || !sidebar || !overlay) return;

    function openSidebar() {
      sidebar.classList.add('show');
      overlay.classList.add('show');
      userMenu.setAttribute('aria-expanded', 'true');
      sidebar.querySelector('a').focus();
    }

    function closeSidebar() {
      sidebar.classList.remove('show');
      overlay.classList.remove('show');
      userMenu.setAttribute('aria-expanded', 'false');
    }

    userMenu.addEventListener('click', (e) => {
      e.stopPropagation();
      if (sidebar.classList.contains('show')) {
        closeSidebar();
      } else {
        openSidebar();
      }
    });

    document.addEventListener('click', (e) => {
      const isClickInside = sidebar.contains(e.target) || userMenu.contains(e.target);
      if (!isClickInside && sidebar.classList.contains('show')) {
        closeSidebar();
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && sidebar.classList.contains('show')) {
        closeSidebar();
        userMenu.focus();
      }
    });
  });
})();
