-- En el PDF, el mapa completo (figura 1) va solo en una página apaisada, para que se lea.
-- La página también gira en el visor (xdvipdfmx: /Rotate 90), sin depender de pdflscape.
function Figure(el)
  if not FORMAT:match("latex") then return nil end
  local es_mapa = false
  el:walk({ Image = function(img)
    if img.src:match("01_mapa_completo") then es_mapa = true end
  end })
  if not es_mapa then return nil end
  return {
    pandoc.RawBlock("latex", "\\begin{landscape}\\thispagestyle{empty}\\special{pdf: put @thispage << /Rotate 90 >>}"),
    el,
    pandoc.RawBlock("latex", "\\end{landscape}"),
  }
end
