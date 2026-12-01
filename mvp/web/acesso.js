/* /acesso — gera o QR Code do endereço público da Jacoteca e liga o tema. */
(function(){
  var CANONICO = "https://jacoteca.jaconias.uk";
  var box = document.getElementById("qrBox");
  var urlEl = document.getElementById("qrUrl");
  var hintEl = document.getElementById("qrHint");
  var btn = document.getElementById("btnImprimir");
  var toggle = document.getElementById("themeToggle");

  if (toggle) toggle.addEventListener("click", function(){ window.biblioToggleTema(); });
  if (btn) btn.addEventListener("click", function(){ window.print(); });

  function endereco(){
    var h = location.hostname;
    var local = (h === "localhost" || h === "127.0.0.1" || h === "" || /^192\.168\.|^10\./.test(h));
    return (local ? CANONICO : location.origin) + "/login";
  }

  var url = endereco();
  try{
    var qr = qrcode(0, "M");
    qr.addData(url);
    qr.make();
    // SVG escalável: o CSS controla o tamanho, a matriz fica nítida em qualquer tela/print.
    box.innerHTML = qr.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
  }catch(e){
    box.innerHTML = "";
    if (hintEl) hintEl.className = "qr-erro";
    if (hintEl) hintEl.textContent = "Não foi possível gerar o QR Code. Abra " + url + " no celular.";
  }
  if (urlEl) urlEl.textContent = url.replace(/^https?:\/\//, "").replace(/\/login$/, "");
  if (urlEl) urlEl.title = url;
})();
