namespace CafeAdmin.Data.Requests;

public class MenuUpdateRequest
{
    public string? ItemName { get; set; }
    public decimal? Price { get; set; }
    public string? IngredientsAndTags { get; set; }
    public bool? InStock { get; set; }
}

public class BusinessUpdateRequest
{
    public string? Name { get; set; }
    public string? Address { get; set; }
    public string? WorkingHours { get; set; }
    public string? MenuUrl { get; set; }
    public string? LocationUrl { get; set; }
    public double? Latitude { get; set; }
    public double? Longitude { get; set; }
    public string? BotInstructions { get; set; }
    public bool? IsActive { get; set; }
}
