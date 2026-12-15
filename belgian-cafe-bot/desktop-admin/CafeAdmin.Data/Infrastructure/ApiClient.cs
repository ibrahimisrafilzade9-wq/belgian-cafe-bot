using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace CafeAdmin.Data.Infrastructure;

public sealed class ApiClient : IDisposable
{
    private readonly HttpClient _http;
    public string BusinessId { get; }

    public ApiClient(ApiSettings settings)
    {
        BusinessId = settings.BusinessId;
        _http = new HttpClient
        {
            BaseAddress = new Uri(settings.BaseUrl.TrimEnd('/') + "/"),
            Timeout = TimeSpan.FromSeconds(20)
        };
        if (!string.IsNullOrWhiteSpace(settings.ApiKey))
            _http.DefaultRequestHeaders.Add("X-API-Key", settings.ApiKey);
    }

    public Task<JsonElement> GetAsync(string path) => SendAsync(HttpMethod.Get, path, null);
    public Task<JsonElement> PostAsync(string path, object body) => SendAsync(HttpMethod.Post, path, body);
    public Task<JsonElement> PatchAsync(string path, object body) => SendAsync(HttpMethod.Patch, path, body);
    public Task<JsonElement> DeleteAsync(string path) => SendAsync(HttpMethod.Delete, path, null);

    private async Task<JsonElement> SendAsync(HttpMethod method, string path, object? body)
    {
        using var request = new HttpRequestMessage(method, path);
        if (body is not null)
        {
            request.Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json");
        }

        string text;
        try
        {
            using var response = await _http.SendAsync(request);
            text = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                var detail = text.Length > 300 ? text[..300] : text;
                throw new CafeApiException($"Backend xəta qaytardı ({(int)response.StatusCode}): {detail}");
            }
        }
        catch (CafeApiException)
        {
            throw;
        }
        catch (TaskCanceledException ex)
        {
            throw new CafeApiException("Backend cavab vermədi (vaxt bitdi).", ex);
        }
        catch (HttpRequestException ex)
        {
            throw new CafeApiException("Backend-ə qoşulmaq mümkün olmadı. uvicorn işləyirmi? (" + _http.BaseAddress + ")", ex);
        }

        if (string.IsNullOrWhiteSpace(text)) return default;
        try
        {
            using var doc = JsonDocument.Parse(text);
            return doc.RootElement.Clone();
        }
        catch (JsonException ex)
        {
            throw new CafeApiException("Backend cavabını oxumaq mümkün olmadı: " + ex.Message, ex);
        }
    }

    public void Dispose() => _http.Dispose();
}
