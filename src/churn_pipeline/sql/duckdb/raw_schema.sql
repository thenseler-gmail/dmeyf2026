SELECT column_name, data_type FROM information_schema.columns
WHERE table_schema = 'core' AND table_name = 'clientes_mes'
ORDER BY ordinal_position;
