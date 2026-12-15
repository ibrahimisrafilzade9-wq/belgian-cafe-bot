namespace CafeAdmin.Data.Infrastructure;

public class ApiSettings
{
    public string BaseUrl { get; set; } = "http://127.0.0.1:8000";
    public string BusinessId { get; set; } = "";
    public string ApiKey { get; set; } = "";
}

public class CafeApiException : Exception
{
    public CafeApiException(string message, Exception? inner = null) : base(message, inner) { }
}
