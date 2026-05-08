<!-- markdownlint-disable -->

# API Overview

## Modules

- [`helpers.refresh_tokens`](./helpers.refresh_tokens.md#module-helpersrefresh_tokens)
- [`main`](./main.md#module-main)
- [`swarm_requests`](./swarm_requests.md#module-swarm_requests): Created on Tue Nov 14 14:45:42 2023
- [`helpers.log_io_load`](./helpers.log_io_load.md#module-helperslog_io_load): Created on Thu Mar 26 15:04:44 2026

## Classes

- [`swarm_requests.PreserveAuthAdapter`](./swarm_requests.md#class-preserveauthadapter): this is added to act the same as curl --location-trusted

## Functions

- [`refresh_tokens.generate_secret_key`](./helpers.refresh_tokens.md#function-generate_secret_key): Generates a secure, random string to use as the AWS Secret Key.
- [`refresh_tokens.get_new_token`](./helpers.refresh_tokens.md#function-get_new_token)
- [`refresh_tokens.update_env_file`](./helpers.refresh_tokens.md#function-update_env_file)
- [`main.main`](./main.md#function-main)
- [`swarm_requests.get_md5`](./swarm_requests.md#function-get_md5): Poc concept function to foind object md5
- [`swarm_requests.swarm_http`](./swarm_requests.md#function-swarm_http)
- [`log_io_load.log_io_load`](./helpers.log_io_load.md#function-log_io_load): Decorator that logs the I/O load of a function.


---

_This file was automatically generated via [lazydocs](https://github.com/ml-tooling/lazydocs)._
