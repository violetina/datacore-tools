# -*- coding: utf-8 -*-

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Nov 14 14:45:42 2023


@author: tina
"""
import os
import logging
import shutil
import time
import requests
from urllib3.exceptions import InsecureRequestWarning
from requests.auth import HTTPDigestAuth
# from requests.adapters import HTTPAdapter, Retry
import base64
import binascii
from elasticsearch import Elasticsearch
from elasticsearch.helpers import scan
import concurrent.futures
from viaa.configuration import ConfigParser
from helpers.log_io_load import log_io_load



config_parser = ConfigParser()
config = config_parser.app_cfg


SWARM_DOMAIN = os.environ.get('SWARM_DOMAIN','s3.example.com')
SWARM_USER = os.environ.get('SWARM_USER','testuser')
SWARM_PASSWORD = os.environ.get('SWARM_USER','testuser')

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(name)-6s %(levelname)-8s %(message)s",
    datefmt="%m-%d %H:%M",
    filename="castor_requests.log",
    filemode="a",
)
console = logging.StreamHandler()
console.setLevel(logging.DEBUG)
formatter = logging.Formatter("%(name)-6s: %(levelname)-8s %(message)s")
console.setFormatter(formatter)
logging.getLogger("datacore_requests").addHandler(console)


ES_CONN = "http://do-mgm-ses-03.do.viaa.be:9200"


es = Elasticsearch(hosts=ES_CONN, verify_certs=False)


DEFAULT_CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB
DEFAULT_NUM_THREADS = 4
# Min size to attempt multipart if num_threads > 1
MIN_SIZE_FOR_MULTIPART = DEFAULT_CHUNK_SIZE // 2


###################
# TODO add to config.yaml


##########


def get_md5(url):
    """Poc concept function to foind object md5"""
    _response = swarm_http(
        url, "HEAD", None, None, None, None
    )
    status_code = _response[0]
    response = {"status_code": status_code,
                'headers': _response[1],
                'text': _response[2]
                }
    logger.info(f'statuscode: {status_code}')

    if int(status_code) == 412:
        raise Exception('Unauthorized')
    if int(status_code) == 404:
        raise FileNotFoundError()
    if int(status_code) >= 500:
        raise Exception(f'RequestsError={status_code}')
    md5 = ""
    castor_composite_md5 = ""
    size = ""
    etag = ""
    cid = ""
    upload_composite_md5 = ""
    domain = ""
    swarm_domain_param = ""
    _object_key = url.split('/')[4]

    try:
        object_key, swarm_domain_param = _object_key.split('?')
        swarm_domain_param = swarm_domain_param.split('=')[1]
    except Exception:
        object_key = _object_key
        logger.debug('***************** no domain parm extracted ************')
        # raise(ValueError)
    bucket = url.split('/')[3]
    logger.debug(
        f"Response headers for objectkey: {object_key} {response}"
        # fields={"object_headers": dict(response.headers)},
    )

    try:
        etag = response["headers"].get("Etag")
        etag = etag.replace('"', "")
        cid = response["headers"].get("Castor-System-Cid")
        size = response["headers"].get("Content-Length")
        size = int(size)
        domain = response["headers"].get("Castor-System-Domain")
        if response["headers"].get("X-Composite-MD5-Meta") is not None:
            upload_composite_md5 = response["headers"].get(
                "X-Composite-MD5-Meta")
        if response["headers"].get("Castor-System-CompositeMD5") is not None:
            castor_composite_md5 = response["headers"].get(
                "Castor-System-CompositeMD5"
            )
        if response["headers"].get("x-md5sum-meta") is not None:
            md5 = response["headers"].get("x-md5sum-meta")
        if response["headers"].get("Content-MD5") is not None:
            _md5 = base64.b64decode(response["headers"].get("Content-MD5"))
            print(f'___Content-MD5____{_md5}______')
            dec_md5 = binascii.b2a_hex(_md5).decode("utf-8")
            print(f'___Content-MD5_ decode___{dec_md5}______')

    except AttributeError as atr_e:
        logger.error(str(response["headers"]) + " " + str(atr_e))
    except ValueError as val_e:
        logger.warning("Error fetching object metadata: %s", val_e)
    fields = {
        "swarm_domain_param": swarm_domain_param,
        "md5": md5,
        "size": size,
        "object_key": object_key,
        "bucket": bucket,
        "X-Composite-MD5-Meta": upload_composite_md5,
        "Castor-System-Domain": domain,
        "Castor-System-Cid": cid,
        "Castor-System-CompositeMD5": castor_composite_md5,
    }
    logger.info(str(fields))
    return fields


# TODOmove to helpers package
class PreserveAuthAdapter(requests.adapters.HTTPAdapter):
    '''this is added to act the same as curl --location-trusted
    (keep auth headers on redirects)'''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.auth = None

    def request(self, request, options, method):
        """set auth HEADER"""
        if self.auth is None:
            self.auth = request.auth

        # Copy the authorization header to the new request
        if self.auth is not None:
            request.headers["Authorization"] = self.auth.prepare_request(
                request
            )

        # Handle redirects manually
        while True:
            response = super().request(request, options)
            if response.status_code < 300:
                return response
            # Extract the new URL from the Location header
            new_url = response.headers["Location"]
            # Create a new request for the redirected URL
            new_request = requests.Request(method, new_url)
            # Copy the headers from the original request
            for header, value in request.headers.items():
                new_request.headers[header] = value
            # Use the same auth credentials for the redirected request
            new_request.auth = self.auth
            request = new_request


## TODO create class with scroll methode
def _scroll_check(method='HEAD'):
    """check an object with HHEAD"""
    index = "index_do-objstore-01.do.viaa.be1"
    bOrked_files = []
    bucket = 'mam-highresvideo'
    # filter= "filter": [ { "range": { "tmBorn": { "lte": 1727635008 } } } ]

    host = 'swarmget.do.viaa.be'
    # production video vrt oud jong
    query = {
        "query": {
            "bool": {
                "must": [
                    {
                        "term": {
                            "contextid": "a0e4aad08eadbc0108cdca04e023b4ea"
                        }
                    }
                ],
                # "minimum_should_match": 1
                "filter": [{"range": {"tmBorn": {"lte": 1740836535}}}]

            }
        },


        "sort": [{"tmBorn": {"order": "asc"}}]

    }
    ## TODO add sort opttion
    # sort = [{"tmBorn": {"order": "asc"}}]
    for hit in scan(es, index=index, query=query):

        logger.debug(str(hit["_source"]))

        object_to_check = hit["_source"]["name"]
        _url = os.path.join(host, bucket, object_to_check)
        req_type = 'http'
        swarm_domain_param = f'?domain={SWARM_DOMAIN}'
        url = str(req_type + '://' + _url + swarm_domain_param)
        logger.warning("_______DELETING_____: %s", object_to_check)
        check_ = swarm_http(
            url,
            method,
        )
        if check_[0] == 200:
            logger.info(object_to_check + ' DELETED')
        elif check_[0] >= 400:
            logger.error(object_to_check + ' NOT FOUND')
            bOrked_files.append(object_to_check)

    return bOrked_files


# for Multipart Download
# @retry(
#     (ConnectionError, ConnectionTimeout),
#     tries=4,
#     delay=1,
#     backoff=3,
#     max_delay=5,
# )
@log_io_load
def _download_chunk(args):
    """Helper function to download a single chunk, intended for ThreadPoolExecutor."""
    (url, start_byte, end_byte, outfile_path,
     user, password, domain_for_params, request_params,
     adapter_max_retries, get_timeout, head_response_headers) = args

    thread_logger = logging.getLogger(f"chunk-{start_byte}-{end_byte}")
    thread_logger.info(f"Starting download for bytes {start_byte}-{end_byte}")

    # Each thread MUST create its own Session and Auth object,
    # especially with stateful auth mechanisms like HTTPDigestAuth.
    chunk_session = requests.Session()
    if user and password:
        chunk_auth = HTTPDigestAuth(user, password)
    else:
        chunk_auth = None  # No auth

    # If the PreserveAuthAdapter is fixed and necessary, mount it here:
    chunk_adapter = PreserveAuthAdapter(max_retries=adapter_max_retries)
    chunk_session.mount("http://", chunk_adapter)
    # chunk_session.mount("https://", chunk_adapter)

    headers = {'Range': f'bytes={start_byte}-{end_byte}'}
    # Carry over relevant headers from initial HEAD
    # if needed (e.g., cookies not handled by session yet)
    # For now, assuming session handles cookies,
    try:
        with chunk_session.get(
            url,
            auth=chunk_auth,
            params=request_params,  # Use the params tuple directly
            headers=headers,
            stream=True,
            timeout=get_timeout,
            allow_redirects=True  # Important for chunks too
        ) as r:
            r.raise_for_status()

            if r.status_code != 206:  # Partial Content
                thread_logger.warning(
                    f"Expected 206 (Partial Content) got {r.status_code}. "
                    "This may cause issues,server didn't honor the range?")
                # If it's a 200 OK and it's the first chunk,
                # and total_size matches Content-Length,
                # it might mean the server sent the whole file.
                #  This logic can get complex.
                # For now, we proceed but this is a point of potential failure.

            # Content-Range header can be useful for verification:
            # e.g., "bytes 0-999/12345"
            content_range_header = r.headers.get('Content-Range')
            thread_logger.debug(f"Received chunk with headers: {r.headers}")

            # File is pre-allocated. Open in 'r+b' to seek and write.
            with open(outfile_path, 'r+b') as f:
                f.seek(start_byte)
                bytes_written_for_chunk = 0
                # Read in reasonably sized sub-chunks
                for content_chunk in r.iter_content(chunk_size=8192*4):
                    f.write(content_chunk)
                    bytes_written_for_chunk += len(content_chunk)

            thread_logger.info(f"Finished writing {bytes_written_for_chunk} \
                               bytes for range {start_byte}-{end_byte}. "
                               f"Server Content-Range: {content_range_header}")
            return start_byte, end_byte, bytes_written_for_chunk, content_range_header

    except requests.exceptions.RequestException as e:
        thread_logger.error(
            f"Download failed for chunk {start_byte}-{end_byte}: {e}")
        if hasattr(e, 'response') and e.response is not None:
            thread_logger.error(
                f"Response status: {e.response.status_code}, \
                    Headers: {e.response.headers}, Text: {e.response.text[:200]}")
        raise
    except IOError as e:
        thread_logger.error(
            f"File write error for chunk {start_byte}-{end_byte}: {e}")
        raise


def swarm_http(
    url, method, outfile=None, domain=None,
    swarm_user=None, swarm_password=None,
    chunk_size=DEFAULT_CHUNK_SIZE, num_threads=DEFAULT_NUM_THREADS,
    head_timeout=15, get_timeout=(15, 120)  # (connect_timeout, read_timeout)
):
    # Resolve credentials and domain using defaults if not provided
    user = SWARM_USER
    password =SWARM_PASSWORD
    effective_domain = SWARM_DOMAIN

    logger.info(f"Initiating {method} request for URL: {url}")
    if outfile:
        logger.info(f"Output file target: {outfile}")
    request_params_list = []
    if effective_domain:
        request_params_list.append(("domain", effective_domain))

    main_session = requests.Session()
    main_auth = HTTPDigestAuth(user, password) if user and password else None

    try:
        if method.upper() == "MULTIPART_GET":
            if not outfile:
                logger.error(
                    "Output file (outfile) must be specified for MULTIPART_GET.")
                raise ValueError("Output file is required for MULTIPART_GET.")

            logger.info(
                f"Attempting MULTIPART_GET: Chunks: {chunk_size}B,\
                    Threads: {num_threads}")

            # HEAD request to get file size and check range support
            logger.debug("Sending HEAD request to get file metadata...")
            head_r = main_session.head(
                url, auth=main_auth, params=request_params_list,
                allow_redirects=True, timeout=head_timeout
            )
            head_r.raise_for_status()
            logger.debug(f"HEAD response headers: {head_r.headers}")

            content_length_str = head_r.headers.get('Content-Length')
            accept_ranges = head_r.headers.get('Accept-Ranges', '').lower()

            if not content_length_str:
                logger.warning(
                    "Content-Length not provided by server. Falling back to standard GET.")
                return swarm_http(url, "GET", outfile, effective_domain,
                                  user, password, get_timeout=get_timeout)

            total_size = int(content_length_str)
            if total_size == 0:
                logger.info("File size is 0 bytes. Creating empty file.")
                with open(outfile, 'wb') as f:  # Create empty file
                    pass
                return "200", head_r.headers, "Empty file created."
            # Disabled
            if 'bytes' not in accept_ranges:
                logger.warning(
                    f"Server does not support 'bytes' rangerequests\
                        (Accept-Ranges: {accept_ranges}).\
                            Falling back to standard GET.")
            #     return swarm_http(url, "GET", outfile, effective_domain, user, password, get_timeout=get_timeout)

            if total_size < MIN_SIZE_FOR_MULTIPART and num_threads > 1:
                logger.info(
                    f"File size ({total_size}B) is small.\
                        Falling back to standard GET for efficiency.")
                return swarm_http(url, "GET", outfile, effective_domain,
                                  user, password, get_timeout=get_timeout)

            logger.info(
                f"Total file size: {total_size} bytes. Server supports range requests.")
            # todo resume if exists
            # Pre-allocate output file
            with open(outfile, 'wb') as f:
                if total_size > 0:  # Avoid error on zero-byte files for seek
                    f.seek(total_size - 1)
                    f.write(b'\0')
            logger.info(
                f"Output file {outfile} pre-allocated to {total_size} bytes.")

            # Generate chunk download tasks
            # Pass copy of head headers for context
            tasks_args_list = []
            current_byte = 0
            while current_byte < total_size:
                end_byte = min(current_byte + chunk_size - 1, total_size - 1)
                tasks_args_list.append((
                    url, current_byte, end_byte, outfile,
                    user, password, effective_domain, request_params_list,

                    3, get_timeout, head_r.headers.copy()
                ))
                current_byte += chunk_size

            logger.info(f"Download divided into {len(tasks_args_list)} tasks.")

            # Execute download tasks in parallel
            start_time = time.monotonic()
            actual_num_threads = min(num_threads, len(tasks_args_list))
            logger.info(f"Using {actual_num_threads} worker threads.")
            completed_chunks = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=actual_num_threads) as executor:
                future_to_task = {
                    executor.submit(_download_chunk, task_args): task_args
                    for task_args in tasks_args_list
                }
                for future in concurrent.futures.as_completed(future_to_task):
                    task_details = future_to_task[future]
                    try:
                        s_byte, e_byte, written_bytes, c_range = future.result()
                        logger.info(
                            f"Chunk {s_byte}-{e_byte} completed. \
                                Bytes written: {written_bytes}. Server Range: {c_range}")
                        completed_chunks += 1
                    except Exception as exc:
                        logger.error(
                            f"Chunk starting at {task_details[1]} failed: {exc}")
                        # Option: Could implement retries for specific chunks here
                        # For now, re-raising will stop the multipart download process
                        # Attempt to cancel pending
                        executor.shutdown(wait=False, cancel_futures=True)
                        # Propagate error to stop all
                        raise ConnectionError(exc)

            end_time = time.monotonic()

            if completed_chunks == len(tasks_args_list):
                final_size = os.path.getsize(outfile)
                if final_size != total_size:
                    logger.error(
                        f"CRITICAL: Final file size ({final_size}) \
                            MISMATCHES expected ({total_size})!")
                    raise IOError(
                        f"Multipart download size error. Expected {total_size}\
                            got {final_size}.")

                logger.info("All chunks downloaded successfully.")
                duration = end_time - start_time
                if duration > 0:
                    speed_bps = total_size / duration
                    speed_mbps = speed_bps / (1024 * 1024)
                    logger.info(
                        f"Total Time: {duration:.2f}s. \
                            Avg Speed: {speed_mbps:.2f} MB/s.")
                else:
                    logger.info(
                        "Download was instantaneous or too fast to calculate meaningful speed.")
                return "200_MULTIPART_SUCCESS", head_r.headers, f"Successfully downloaded {total_size} bytes to {outfile}"
            else:
                raise Exception(
                    f"Multipart download failed: \
                        Only {completed_chunks}/{len(tasks_args_list)} chunks succeeded.")

        elif method.upper() == "GET":
            if not outfile:
                raise ValueError(
                    "Output file (outfile) must be specified for GET.")

            # Use main_session and main_auth for a standard GET
            with open(outfile, 'wb') as file_:
                start_time = time.monotonic()
                with main_session.get(
                    url, auth=main_auth, params=request_params_list,
                    allow_redirects=True, stream=True, timeout=get_timeout
                ) as r:
                    logger.info(f"GET Response Status: {r.status_code}")
                    r.raise_for_status()
                    shutil.copyfileobj(r.raw, file_)
                end_time = time.monotonic()

            duration = end_time - start_time
            downloaded_bytes = os.path.getsize(outfile)
            logger.info(f"File Size: {downloaded_bytes} bytes")
            if duration > 0:
                speed_bps = downloaded_bytes / duration
                speed_mbps = speed_bps / (1024 * 1024)
                logger.info(
                    f"Time Taken:{duration:.2f}s.Speed:{speed_mbps:.2f} MB/s.")
            else:
                logger.info(
                    "Download was instantaneous or too fast speed.")
            # r.text not useful for binary
            return str(r.status_code), r.headers, f"{downloaded_bytes} bytes."

        elif method.upper() == "HEAD":
            r = main_session.head(
                url, auth=main_auth, params=request_params_list,
                allow_redirects=True, timeout=head_timeout
            )
            r.raise_for_status()
            logger.debug(f"HEAD Headers: {r.headers}")
            logger.info(f"{r.status_code} for {url}")
            return str(r.status_code), r.headers, ""  # No body for HEAD
        # mind the _ !!!!!!
        elif method.upper() == "_DELETE":
            r = main_session.delete(
                url, auth=main_auth, params=request_params_list,
                allow_redirects=True, timeout=get_timeout
            )
            r.raise_for_status()
            logger.debug(f"DELETE Headers: {r.headers}")
            logger.info(f"{r.status_code} for {url}")
            return str(r.status_code), r.headers, r.text

        elif method.upper() == "POST":  # todo rename to PUT
            if not outfile or not os.path.exists(outfile):
                raise FileNotFoundError(
                    f"POST source file '{outfile}' not found or not specified.")

            with open(outfile, 'rb') as f_data:
                data_to_send = f_data.read()

            length = len(data_to_send)
            logger.info(f"Uploading {length} Bytes from {outfile} to {url}")

            r = main_session.post(
                url, data=data_to_send, auth=main_auth, params=request_params_list,
                # Original custom header
                allow_redirects=True, headers={"x-meemoo-test": "upload"},
                timeout=get_timeout
            )
            r.raise_for_status()
            # Log snippet of text
            logger.info(
                f"POST Response: {r.status_code}, Text: {r.text[:200]}...")
            return str(r.status_code), r.headers, r.text

        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP error during {method} {url}: {e}")
        if e.response is not None:
            logger.error(
                f"Status: {e.response.status_code}, \
                    Response Headers: {e.response.headers},\
                        Response Text: {e.response.text[:500]}...")
        raise
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed during {method} {url}: {e}")
        raise
    except IOError as e:
        logger.error(
            f"File I/O error during {method} {url} (outfile: {outfile}): {e}")
        raise
    except Exception as e:
        logger.error(
            f"An unexpected error occurred during {method} {url}: {e}",
            exc_info=True)
        raise
    finally:
        main_session.close()


def _test_multipart_get(url):
    print("\n--- Testing MULTIPART_GET  setting 8 / 24 ---")
    multipart_outfile = "downloaded_multipart_file.dat"
    try:
        status, headers, text = swarm_http(
            url, "MULTIPART_GET", outfile=multipart_outfile,
            # Pass None for user/pass if server doesn't need auth or for public URLs
            chunk_size=8 * 1024 * 1024,  # 10MB chunks
            num_threads=24
        )
        print(
            f"MULTIPART_GET Result: Status='{status}', File='{multipart_outfile}'")
        if os.path.exists(multipart_outfile):
            print(
                f"Downloaded file size: {os.path.getsize(multipart_outfile)} bytes")
            # os.remove(multipart_outfile) # Clean up
    except Exception as e:
        print(f"MULTIPART_GET Test FAILED: {e}")


if __name__ == "__main__":
    _scroll_check()
    object_key = "202603310239234010027004122005056B94AED0000009556B00000D0F000092.mp4"
    bucket = 'mam-highresvideo'
    host = 'swarmget.do.viaa.be'
    _url = os.path.join(host, bucket, object_key)
    req_type = 'http'
    swarm_domain_param = '?domain=s3.viaa.be'
    url = str(req_type + '://' + _url + swarm_domain_param)
    (url)
    print(get_md5(url))
    _test_multipart_get(url)
    print("\n--- Testing MULTIPART_GET setting25/8 ---")
    multipart_outfile = f"./{object_key}"
    try:
        status, headers, text = swarm_http(
            url, "MULTIPART_GET", outfile=multipart_outfile,
            # Pass None for user/pass if server doesn't need auth, public URLs
            chunk_size=25 * 1024 * 1024,  # 25MB chunks
            num_threads=8
        )
        print(
            f"MULTIPART_GET: Status='{status}', File='{multipart_outfile}'")
        if os.path.exists(multipart_outfile):
            print(
                f"Downloaded file: {os.path.getsize(multipart_outfile)} bytes")
            # os.remove(multipart_outfile) # Clean up
    except Exception as e:
        print(f"MULTIPART_GET Test FAILED: {e}")
