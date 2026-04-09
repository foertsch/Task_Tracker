library(rstudioapi)
dir <- dirname(getSourceEditorContext()$path)


# Path to python script
python_script <- paste0(dir,"/maintenance/export_to_notes.py")

print(python_script)

# File to send
shopping_file <- paste0(dir,"/shopping.txt")

print(shopping_file)


# Build command
cmd <- sprintf("python3 %s %s", python_script, shopping_file)

# Run it
system(cmd)
