# Task Tracker - R Package Installer
# Run this script to install required packages:
#   Rscript scripts/install_packages.R

required_packages <- c("shiny", "tibble", "dplyr", "ggplot2", "jsonlite")

cat("Task Tracker - Installing required R packages\n")
cat("==============================================\n\n")

install_if_missing <- function(pkg) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    cat(sprintf("Installing %s...\n", pkg))
    install.packages(pkg, repos = "https://cloud.r-project.org/", quiet = TRUE)
    if (requireNamespace(pkg, quietly = TRUE)) {
      cat(sprintf("  ✓ %s installed successfully\n", pkg))
    } else {
      cat(sprintf("  ✗ Failed to install %s\n", pkg))
      return(FALSE)
    }
  } else {
    cat(sprintf("  ✓ %s already installed\n", pkg))
  }
  return(TRUE)
}

cat("Checking packages:\n")
results <- sapply(required_packages, install_if_missing)

cat("\n")
if (all(results)) {
  cat("All packages installed successfully!\n")
  cat("You can now run Task Tracker.\n")
} else {
  cat("Some packages failed to install.\n")
  cat("Try running R as administrator or check your internet connection.\n")
  quit(status = 1)
}
