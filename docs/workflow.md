# Workflow for Datacore S3 Helpers and Tools

This document outlines the standard operating procedure for this infrastructure project.


### Makefile Target rotate-tokens

```mermaid
flowchart LR
    A["Edit source-me.sh"] --> B["source source-me.sh"]
    B --> C["make rotate-tokens"]
    C --> D["Tokens: src/datacore_tools/.env.s3 "]
```

### Test Transfer

```mermaid
flowchart LR
    A["Edit source-me.sh"] --> B["source source-me.sh"]
    B --> C["make test-multipartget"]
    B --> E["log speed / io-load" / params ]
    C --> D["Remove tested file if needed"]
```


## POC auto chuck test

- wrfite a scripts that tests different params of the class and evaluates fastest option


---

