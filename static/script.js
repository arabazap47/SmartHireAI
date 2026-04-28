// Initialize Lucide Icons
lucide.createIcons();

// 1. Loading Screen Logic
window.addEventListener('load', () => {
    const loader = document.getElementById('loader');
    setTimeout(() => {
        loader.style.opacity = '0';
        setTimeout(() => loader.style.display = 'none', 500);
    }, 1500); // Simulated AI initialization
});

// 2. Animated Typing Effect
const words = ["AI", "Confidence", "Precision", "Smart Insights"];
let i = 0;
let j = 0;
let currentWord = "";
let isDeleting = false;

function typeEffect() {
    currentWord = words[i];
    const target = document.querySelector(".typing");
    
    if (isDeleting) {
        target.textContent = currentWord.substring(0, j - 1);
        j--;
    } else {
        target.textContent = currentWord.substring(0, j + 1);
        j++;
    }

    let speed = isDeleting ? 100 : 200;

    if (!isDeleting && j === currentWord.length) {
        isDeleting = true;
        speed = 2000; // Pause at end
    } else if (isDeleting && j === 0) {
        isDeleting = false;
        i = (i + 1) % words.length;
        speed = 500;
    }

    setTimeout(typeEffect, speed);
}

typeEffect();

// 3. Scroll Reveal Animation
function reveal() {
    const reveals = document.querySelectorAll(".reveal");
    reveals.forEach(window_element => {
        const windowHeight = window.innerHeight;
        const elementTop = window_element.getBoundingClientRect().top;
        const elementVisible = 150;
        if (elementTop < windowHeight - elementVisible) {
            window_element.classList.add("active");
        }
    });
}

window.addEventListener("scroll", reveal);


// password toggle show
function togglePassword() {
    const input = document.getElementById("password");

    if (input.type === "password") {
        input.type = "text";
    } else {
        input.type = "password";
    }
}
const password = document.getElementById("password");
const passError = document.getElementById("passError");

password.addEventListener("input", () => {
  if(password.value.length < 8){
    passError.innerText = "Password must be at least 8 characters";
  } else {
    passError.innerText = "";
  }
});