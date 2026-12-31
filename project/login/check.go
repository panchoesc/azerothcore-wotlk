// Local integration probe. Run with the client's pinned dependencies in e2e/go.mod.
package main

import (
	"fmt"
	"log"
	"os"
	"strings"
	"time"

	"github.com/azerothcore/AzerothGhost/client"
)

func check() error {
	if len(os.Args) != 3 {
		return fmt.Errorf("usage: check USER allow|wrong|banned")
	}
	user, mode := os.Args[1], os.Args[2]
	password := "test" // Same disposable fixture as the local e2e harness.
	var refusal string
	switch mode {
	case "allow":
	case "wrong":
		password = "wrong"
		refusal = "logon proof failed with error code 4"
	case "banned":
		refusal = "logon challenge failed with error code 12"
	default:
		return fmt.Errorf("unknown expectation")
	}
	auth := client.NewAuthClient(user, password)
	realms, err := auth.Authenticate("127.0.0.1:3724")
	if refusal != "" {
		if err == nil || !strings.HasSuffix(err.Error(), refusal) {
			return fmt.Errorf("expected %s, received %v", refusal, err)
		}
		fmt.Println("Refused:", refusal)
		return nil
	}
	if err != nil {
		return err
	}
	if len(realms) == 0 || realms[0].Address != "127.0.0.1:18085" {
		return fmt.Errorf("missing local realm on port 18085")
	}
	world := client.NewWorldClient(strings.ToUpper(user), auth.SessionKey(), func(string, ...interface{}) {})
	defer world.Close()
	lists := make(chan int, 1)
	world.OnCharList = func(chars []client.CharEnumEntry) {
		select {
		case lists <- len(chars):
		default:
		}
	}
	if err := world.Connect(realms[0].Address); err != nil {
		return err
	}
	go world.Run()
	if err := world.WaitForSessionPhase(client.PhaseAuthed, 20*time.Second); err != nil {
		return err
	}
	if err := world.RequestCharList(); err != nil {
		return err
	}
	select {
	case count := <-lists:
		fmt.Println("Reached character list, characters:", count)
		return nil
	case <-time.After(15 * time.Second):
		return fmt.Errorf("no character list received")
	}
}

func main() {
	if err := check(); err != nil {
		log.Fatal(err)
	}
}
