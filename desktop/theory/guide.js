"use strict";

// Both editions use the same semantic heading order. Keep the current section on a language change.
const languageLink = document.getElementById("language");
const headings = [...document.querySelectorAll("article :is(h1,h2,h3,h4,h5,h6)[id]")];
languageLink.addEventListener("click", () => {
  const margin = parseFloat(getComputedStyle(headings[0]).scrollMarginTop) || 0;
  const top = Math.max(margin, document.querySelector("header").getBoundingClientRect().bottom) + 4;
  let current = headings[0];
  for (const heading of headings) {
    if (heading.getBoundingClientRect().top > top) break;
    current = heading;
  }
  if (current) languageLink.hash = current.id;
});
