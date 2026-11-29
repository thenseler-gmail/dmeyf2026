LEFT JOIN clientes_mes $alias
    ON $alias.numero_de_cliente = c.numero_de_cliente
   AND $alias.foto_mes = p.$period
