-- En el PDF, el código en línea (rutas y nombres largos) se corta en "/", "_" y "-"
-- para que no se salga de las columnas de las tablas. Usa \path del paquete url.
local delimitadores = {"|", "!", "+", "@", "="}
function Code(el)
  if not FORMAT:match("latex") or el.text:find("%s") then return nil end
  for _, d in ipairs(delimitadores) do
    if not el.text:find(d, 1, true) then
      return pandoc.RawInline("latex", "\\path" .. d .. el.text .. d)
    end
  end
end
