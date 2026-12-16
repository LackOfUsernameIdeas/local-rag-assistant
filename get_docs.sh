mkdir -p docs
for c in find tar grep systemctl; do man $c | col -bx > docs/$c.txt; done
