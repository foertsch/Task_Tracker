library(shiny)
library(tibble)
library(dplyr)

#debugging
ui <- tagList(
  
  # detect Enter key press
  tags$script("
    $(document).on('keydown', function(e) {
      if (e.key === 'Enter' && $('#task').is(':focus')) {
        console.log('ENTER DETECTED IN JS');
        Shiny.setInputValue('enter_pressed', Date.now(), {priority: 'event'});
      }
    });
  "),
  
  fluidPage(
    titlePanel("Task Tracker"),
    sidebarLayout(
      sidebarPanel(
        textInput("task", "Task", placeholder = "Write a task, annotate it and press Enter"),
        textAreaInput("annotation", "Annotation")
      ),
      mainPanel(
        uiOutput("task_table"),
        textOutput("progress"),
        
        h3("Current Undone Tasks"),
        uiOutput("undone_tasks"),
        
        h3("Tasks Created Today"),
        uiOutput("today_tasks"),
        
        h3("Tasks Completed Today"),
        uiOutput("completed_today_tasks")
      )
    )
  )
)





  
  server <- function(input, output, session) {
    observeEvent(input$enter_pressed, {
      print("ENTER RECEIVED BY SHINY")
    })
  }
  
  
  
shinyApp(ui, server)
