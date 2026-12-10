-- En el PDF, una línea fina gris separa cada fila del cuerpo de las tablas, para que cada
-- fila se lea por separado (pandoc solo pone rayas arriba, bajo el encabezado y al final).
-- Va último: escribe la tabla en LaTeX ya con el código partible y agrega la línea al final
-- de cada fila del cuerpo, menos la última. Las celdas de tablas en markdown no tienen \\.
function Table(t)
  if not FORMAT:match("latex") then return nil end
  local tex = pandoc.write(pandoc.Pandoc({t}), "latex")
  local cabeza, cuerpo = tex:match("^(.-\\endlastfoot\n)(.*)$")
  if not cuerpo then return nil end
  local filas, resto = cuerpo:match("^(.*)(\n\\end{longtable}.*)$")
  if not filas then return nil end
  filas = filas:gsub("\\\\\n", "\\\\ \\filaseparada\n")
  return pandoc.RawBlock("latex", cabeza .. filas .. resto)
end
