import { notifications } from "@mantine/notifications"

export const notifyDatasetAdded = () => {
  notifications.show({ message: "Dataset added", color: "green" })
}

export const notifyDatasetDeleted = (name: string) => {
  notifications.show({ message: `Dataset "${name}" deleted`, color: "green" })
}

export const notifyAlreadyRemoved = () => {
  notifications.show({ message: "That dataset was already removed.", color: "yellow" })
}

export const notifyError = (message = "Something went wrong. Please try again.") => {
  notifications.show({ message, color: "red" })
}
