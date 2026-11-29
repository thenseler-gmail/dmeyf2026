INSERT INTO core.clientes_mes
SELECT * FROM read_csv(?, columns = ?, header = true, auto_detect = false,
                      delim = ',', nullstr = '');
