#include "store.h"

#include "nvs.h"
#include "nvs_flash.h"

static nvs_handle_t s_nvs;

void store_init(void)
{
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        e = nvs_flash_init();
    }
    ESP_ERROR_CHECK(e);
    ESP_ERROR_CHECK(nvs_open("hbl", NVS_READWRITE, &s_nvs));
}

int store_get(const char *key, int def)
{
    int32_t v;
    return s_nvs && nvs_get_i32(s_nvs, key, &v) == ESP_OK ? (int)v : def;
}

void store_set(const char *key, int v)
{
    if (!s_nvs || store_get(key, v + 1) == v) return;
    nvs_set_i32(s_nvs, key, v);
    nvs_commit(s_nvs);
}
