document.addEventListener("DOMContentLoaded", function () {
  // Mobile nav toggle
  const toggleBtn = document.getElementById("mobileNavToggle");
  const navCollapse = document.getElementById("navCollapse");
  if (toggleBtn && navCollapse) {
    toggleBtn.addEventListener("click", function () {
      navCollapse.classList.toggle("open");
    });
  }

  // Accessibility Large Text Toggle
  const largeTextBtn = document.getElementById("largeTextToggle");
  if (localStorage.getItem("wc_large_text") === "1") {
    document.body.classList.add("large-text");
  }
  if (largeTextBtn) {
    largeTextBtn.addEventListener("click", function () {
      document.body.classList.toggle("large-text");
      localStorage.setItem(
        "wc_large_text",
        document.body.classList.contains("large-text") ? "1" : "0"
      );
    });
  }

  // Locality quick-fill for City + PIN Code when a locality from datalist or select is chosen
  const localitySelect = document.getElementById("localityPreset");
  if (localitySelect) {
    localitySelect.addEventListener("change", function () {
      const opt = localitySelect.options[localitySelect.selectedIndex];
      if (!opt || !opt.value) return;
      const cityInput = document.querySelector("input[name='city']");
      const locInput = document.querySelector("input[name='locality'], input[name='ref_locality']");
      const pinInput = document.querySelector("input[name='pincode'], input[name='ref_pincode']");
      if (cityInput && opt.dataset.city) cityInput.value = opt.dataset.city;
      if (locInput) locInput.value = opt.value;
      if (pinInput && opt.dataset.pincode) pinInput.value = opt.dataset.pincode;
    });
  }

  // Optional Browser Geolocation helper
  const gpsBtn = document.getElementById("useGpsBtn");
  const gpsStatus = document.getElementById("gpsStatus");
  if (gpsBtn) {
    gpsBtn.addEventListener("click", function () {
      if (!navigator.geolocation) {
        if (gpsStatus) gpsStatus.textContent = "GPS is not supported by this browser. Please select your locality manually.";
        return;
      }
      if (gpsStatus) gpsStatus.textContent = "Detecting your location...";
      navigator.geolocation.getCurrentPosition(
        function (pos) {
          const latEl = document.getElementById("user_lat");
          const lngEl = document.getElementById("user_lng");
          if (latEl && lngEl) {
            latEl.value = pos.coords.latitude.toFixed(6);
            lngEl.value = pos.coords.longitude.toFixed(6);
          }
          if (gpsStatus) {
            gpsStatus.textContent = "GPS coordinates captured! Click Search to sort by distance.";
          }
          const autoForm = gpsBtn.closest("form");
          if (autoForm && gpsBtn.dataset.autosubmit === "1") {
            autoForm.submit();
          }
        },
        function () {
          if (gpsStatus) {
            gpsStatus.textContent = "GPS permission unavailable. Please choose your locality or PIN code manually.";
          }
        },
        { timeout: 6000 }
      );
    });
  }
});
