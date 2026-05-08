<!-- markdownlint-disable -->

# <kbd>module</kbd> `swarm_requests`
Created on Tue Nov 14 14:45:42 2023 



@author: tina 

**Global Variables**
---------------
- **config**
- **SWARM_DOMAIN**
- **SWARM_USER**
- **SWARM_PASSWORD**
- **ES_CONN**
- **DEFAULT_CHUNK_SIZE**
- **DEFAULT_NUM_THREADS**
- **MIN_SIZE_FOR_MULTIPART**

---

## <kbd>function</kbd> `get_md5`

```python
get_md5(url)
```

Poc concept function to foind object md5 


---

## <kbd>function</kbd> `swarm_http`

```python
swarm_http(
    url,
    method,
    outfile=None,
    domain=None,
    swarm_user=None,
    swarm_password=None,
    chunk_size=10485760,
    num_threads=4,
    head_timeout=15,
    get_timeout=(15, 120)
)
```






---

## <kbd>class</kbd> `PreserveAuthAdapter`
this is added to act the same as curl --location-trusted (keep auth headers on redirects) 

### <kbd>method</kbd> `__init__`

```python
__init__(*args, **kwargs)
```








---

### <kbd>method</kbd> `request`

```python
request(request, options, method)
```

set auth HEADER 




---

_This file was automatically generated via [lazydocs](https://github.com/ml-tooling/lazydocs)._
