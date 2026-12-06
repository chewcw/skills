const theme = document.getElementById('theme');
theme.onclick = () => {
  const dark = document.documentElement.dataset.theme !== 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  theme.textContent = dark ? 'Light theme' : 'Dark theme';
  theme.setAttribute('aria-pressed', String(dark));
};
document.getElementById('print').onclick = () => window.print();
const dialog = document.getElementById('zoom');
const image = document.getElementById('zoom-image');
let scale = 1;
let opener;
function resize() { image.style.width = `${image.naturalWidth * scale}px`; }
document.querySelectorAll('main img').forEach(el => {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'image-button';
  button.setAttribute('aria-label', `Enlarge: ${el.alt || 'Image'}`);
  el.replaceWith(button);
  button.append(el);
  button.onclick = () => {
    opener = button;
    document.getElementById('zoom-title').textContent = el.alt || 'Image';
    image.alt = el.alt;
    image.onload = () => {
      scale = Math.min(1, Math.max(.1, (innerWidth - 90) / image.naturalWidth));
      resize();
    };
    image.src = el.src;
    dialog.showModal();
  };
});
document.getElementById('zoom-close').onclick = () => dialog.close();
dialog.addEventListener('close', () => opener?.focus());
document.getElementById('zoom-in').onclick = () => { scale = Math.min(8, scale * 1.25); resize(); };
document.getElementById('zoom-out').onclick = () => { scale = Math.max(.1, scale / 1.25); resize(); };
dialog.addEventListener('keydown', event => {
  if (event.key === '+' || event.key === '=') document.getElementById('zoom-in').click();
  if (event.key === '-') document.getElementById('zoom-out').click();
});

document.querySelectorAll('.table-wrap .cell').forEach(cell => {
  if (cell.scrollHeight > cell.clientHeight + 1) cell.tabIndex = 0;
});

const reportHeader = document.querySelector('body > header');
function measureHeader() {
  document.documentElement.style.setProperty('--reader-header-height', `${Math.ceil(reportHeader.getBoundingClientRect().height)}px`);
}
new ResizeObserver(measureHeader).observe(reportHeader);
measureHeader();
