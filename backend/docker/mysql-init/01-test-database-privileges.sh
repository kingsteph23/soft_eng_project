#!/bin/sh
# Runs once, when the MySQL container creates a brand-new database volume.
# Lets the app's database user create the temporary test database (test_<name>) used by pytest.
set -e
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" <<SQL
GRANT ALL PRIVILEGES ON \`test\_${MYSQL_DATABASE}\`.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
