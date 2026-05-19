using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Repositorio_OMIE.Datos;
using Repositorio_OMIE.Modelos;
using Repositorio_OMIE.Servicios;
using Repositorio_OMIE.Servicios.Configuracion;

var builder = WebApplication.CreateBuilder(args);

var connectionString = builder.Configuration.GetConnectionString("DefaultConnection")
    ?? throw new InvalidOperationException("Cadena de conexión 'DefaultConnection' no configurada.");

builder.Services.AddDbContext<ContextoBdAplicacion>(options =>
    options.UseSqlServer(
        connectionString,
        sql => sql.MigrationsAssembly(typeof(ContextoBdAplicacion).Assembly.GetName().Name))
        .ConfigureWarnings(w => w.Ignore(RelationalEventId.PendingModelChangesWarning)));

builder.Services.AddIdentity<UsuarioAplicacion, IdentityRole>(options =>
    {
        options.SignIn.RequireConfirmedAccount = false;
        options.Password.RequireDigit = true;
        options.Password.RequireLowercase = false;
        options.Password.RequireUppercase = false;
        options.Password.RequireNonAlphanumeric = false;
        options.Password.RequiredLength = 4;
        options.User.AllowedUserNameCharacters =
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._@+";
    })
    .AddEntityFrameworkStores<ContextoBdAplicacion>()
    .AddDefaultTokenProviders();

builder.Services.AddHttpContextAccessor();

builder.Services.ConfigureApplicationCookie(options =>
{
    options.LoginPath = "/Cuenta/Login";
    options.AccessDeniedPath = "/Cuenta/AccesoDenegado";
});

builder.Services.Configure<OpcionesAlmacenamientoPdf>(
    builder.Configuration.GetSection(OpcionesAlmacenamientoPdf.NombreSeccion));

builder.Services.AddScoped<ServicioAlmacenPdf>();
builder.Services.AddScoped<ServicioCalculoProyecto>();
builder.Services.AddScoped<ServicioPlagioMotorLocal>();
builder.Services.AddScoped<ServicioClientePlagio>();

builder.Services.Configure<OpcionesApiPlagio>(
    builder.Configuration.GetSection(OpcionesApiPlagio.NombreSeccion));
builder.Services.Configure<OpcionesWhatsApp>(
    builder.Configuration.GetSection(OpcionesWhatsApp.NombreSeccion));

builder.Services.AddHttpClient<ServicioClientePlagio>((sp, client) =>
{
    var opciones = sp.GetRequiredService<Microsoft.Extensions.Options.IOptions<OpcionesApiPlagio>>().Value;
    client.BaseAddress = new Uri(opciones.UrlBase.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(opciones.TiempoEsperaSegundos);
});

builder.Services.AddHttpClient<ServicioWhatsApp>((_, client) =>
{
    client.Timeout = TimeSpan.FromSeconds(90);
});

builder.Services.AddSingleton<AdministradorProcesoPuenteWhatsApp>();
builder.Services.AddHostedService<PuenteWhatsAppHostedService>();

builder.Services.AddControllersWithViews();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Inicio/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();

app.UseAuthentication();
app.UseAuthorization();

using (var scope = app.Services.CreateScope())
{
    var sp = scope.ServiceProvider;
    var db = sp.GetRequiredService<ContextoBdAplicacion>();
    var roleManager = sp.GetRequiredService<RoleManager<IdentityRole>>();
    var userManager = sp.GetRequiredService<UserManager<UsuarioAplicacion>>();

    try
    {
        await InicializadorBd.InicializarAsync(db, roleManager, userManager);
    }
    catch (Exception ex)
    {
        var logger = sp.GetRequiredService<ILogger<Program>>();
        logger.LogError(ex,
            "No se pudo inicializar la base de datos. Verifique SQL Server / LocalDB y la cadena en appsettings.");
        if (app.Environment.IsDevelopment())
            throw;
    }
}

app.MapStaticAssets();

app.MapControllerRoute(
    name: "default",
    pattern: "{controller=Cuenta}/{action=Login}/{id?}")
    .WithStaticAssets();

app.Run();
