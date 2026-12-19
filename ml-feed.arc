; Loopback proxy to the Python ML News SQLite telemetry service (port 8768).
; Browser traffic stays same-origin and never calls third-party APIs directly.

(def ml-service-body (endpoint)
  (let url (string "http://127.0.0.1:" (readenv "ML_DATA_PORT" 8768)
                   "/" endpoint
                   "?range=" (urlencode (or arg!range "1y"))
                   "&slug=" (urlencode (or arg!slug ""))
                   "&provider=" (urlencode (or arg!provider ""))
                   "&access=" (urlencode (or arg!access "all"))
                   "&sort=" (urlencode (or arg!sort "blended"))
                   "&view=" (urlencode (or arg!view "models"))
                   "&q=" (urlencode (or arg!q "")))
    (aif (errsafe (http-response url (obj timeout 4 maxtime 8)))
         it!body
         (tostring
           (to-json (obj ok nil status "unavailable" evals 'empty models 'empty releases 'empty
                         error "ML telemetry service is temporarily unavailable."))))))

(def ml-service-output (endpoint)
  (responding type-header*!json
    (prheader "Cache-Control" "no-store")
    (prn)
    (pr (ml-service-body endpoint))))

(defopr ml-evals (ml-service-output "ml-evals"))
(defopr ml-eval (ml-service-output "ml-eval"))
(defopr ml-model (ml-service-output "ml-model"))
(defopr ml-pricing (ml-service-output "ml-pricing"))
(defopr ml-releases (ml-service-output "ml-releases"))
(defopr ml-traffic (ml-service-output "ml-traffic"))
(defopr ml-health (ml-service-output "ml-health"))

; First-party, cookie-free analytics beacon (/p) and summary proxy (/stats-data).
(defopr p
  (let endpoint (string "http://127.0.0.1:" (readenv "ML_DATA_PORT" 8768) "/analytics-ingest")
    (let payload
         (obj event_type (or (arg "ev") (arg "t") "pageview")
              p          (or (arg "p") "/")
              tab        (or (arg "tab") "")
              r          (or (arg "r") "")
              us         (or (arg "us") "")
              um         (or (arg "um") "")
              uc         (or (arg "uc") "")
              u          (or (arg "u") "")
              l          (or (arg "l") "")
              w          (or (arg "w") "0")
              cid        (or (arg "cid") "")
              d          (or (arg "d") "0")
              wd         (or (arg "wd") "0")
              si         (if (me) 1 0)
              ip         (or (the visitor-ip) (ip) "")
              ua         (or (the visitor-agent) ""))
      (errsafe
        (http-response endpoint
          (obj method "POST"
               headers (list (list "Content-Type" "application/json"))
               body (as-json payload)
               timeout 2
               maxtime 3)))))
  (responding type-header*!json
    (prheader "Cache-Control" "no-store")
    (prn)
    (pr "{\"ok\":true}")))

(defopr stats-data
  (let url (string "http://127.0.0.1:" (readenv "ML_DATA_PORT" 8768)
                   "/analytics-summary?range=" (urlencode (or (arg "range") "7d")))
    (responding type-header*!json
      (prheader "Cache-Control" "no-store")
      (prn)
      (pr (aif (errsafe (http-response url (obj timeout 4 maxtime 6)))
               it!body
               "{\"ok\":false,\"error\":\"Analytics service unavailable\"}")))))

; Programmatic SEO, AEO (/llms.txt, /llms-full.txt), sitemap, robots.txt, RSS, and IndexNow proxy
; (production nginx routes these directly to Python via deploy/nginx-mlnews-seo.conf; this keeps local dev identical).
(def ml-seo-path? (p)
  (or (in p "robots.txt" "sitemap.xml" "llms.txt" "llms-full.txt" "rss" "feed" "feed.xml"
            "this-week" "explainers" "evals" "open-weights" "traffic" "pricing" "releases" "labs" "models")
      (begins p "rss/")
      (begins p "og/")
      (begins p "eval/")
      (begins p "lab/")
      (begins p "model/")
      (begins p "indexnow-")))

(= seo-proxy-hook*
   (fn (str path args)
     (when (ml-seo-path? path)
       (let url (string "http://127.0.0.1:" (readenv "ML_DATA_PORT" 8768) "/" path)
         (aif (errsafe (http-response url (obj timeout 4 maxtime 6)))
              (let st (or it!status 200)
                (let ct (or (alref it!headers "content-type")
                            (alref it!headers "Content-Type")
                            "text/html; charset=utf-8")
                  (w/stdout str
                    (prn "HTTP/1.0 " st (if (is st 200) " OK" (is st 404) " Not Found" " Status"))
                    (prn "Content-Type: " ct)
                    (prn "Cache-Control: public, max-age=120")
                    (prn "Connection: close")
                    (prn)
                    (pr (or it!body "")))
                  t))
              nil)))))
