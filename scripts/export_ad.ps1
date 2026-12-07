<#
.SYNOPSIS
    Ekspor data akun dan keanggotaan grup Active Directory untuk pengujian ITGC.

.DESCRIPTION
    Skrip ini HANYA MEMBACA data (read-only) dan menghasilkan dua file CSV
    dengan format yang dipakai oleh tool itgc_audit:
      - ad_users.csv
      - ad_group_members.csv
    Tanggal ditulis dalam format yyyy-MM-dd HH:mm:ss agar tidak bergantung
    pada pengaturan regional Windows.

    Membutuhkan modul ActiveDirectory (RSAT) dan akun dengan hak baca domain.
    File data pegawai (hr_pegawai.csv) diminta terpisah dari bagian SDM.

.EXAMPLE
    .\export_ad.ps1 -OutDir .\data
#>
param(
    [string]$OutDir = ".\data"
)

Import-Module ActiveDirectory
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Format-Date($d) {
    if ($null -eq $d) { return "" }
    return $d.ToString("yyyy-MM-dd HH:mm:ss", [System.Globalization.CultureInfo]::InvariantCulture)
}

$props = "DisplayName", "EmployeeID", "Department", "Title", "Enabled", "WhenCreated",
         "LastLogonDate", "PasswordLastSet", "PasswordNeverExpires", "Description"

Get-ADUser -Filter * -Properties $props |
    Select-Object SamAccountName, DisplayName, EmployeeID, Department, Title, Enabled,
        @{ n = "WhenCreated";     e = { Format-Date $_.WhenCreated } },
        @{ n = "LastLogonDate";   e = { Format-Date $_.LastLogonDate } },
        @{ n = "PasswordLastSet"; e = { Format-Date $_.PasswordLastSet } },
        PasswordNeverExpires, Description |
    Export-Csv -Path (Join-Path $OutDir "ad_users.csv") -NoTypeInformation -Encoding UTF8

# -Recursive: anggota grup bersarang (nested group) ikut dihitung sebagai anggota
Get-ADGroup -Filter * | ForEach-Object {
    $group = $_.Name
    Get-ADGroupMember -Identity $_ -Recursive -ErrorAction SilentlyContinue |
        Where-Object { $_.objectClass -eq "user" } |
        Select-Object @{ n = "GroupName"; e = { $group } }, SamAccountName
} | Export-Csv -Path (Join-Path $OutDir "ad_group_members.csv") -NoTypeInformation -Encoding UTF8

# Catat hash file sebagai bukti integritas saat serah terima data
Get-ChildItem $OutDir -Filter "ad_*.csv" | Get-FileHash -Algorithm SHA256 |
    Select-Object @{ n = "File"; e = { Split-Path $_.Path -Leaf } }, Hash |
    Format-Table -AutoSize
