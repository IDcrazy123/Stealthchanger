# Klipper extra: retry Cartographer touch homing after nozzle re-cleaning.
#
# Standard Klipper G-code macros cannot catch CommandError from a Python
# command handler, and letting CommandError propagate aborts PRINT_START and
# triggers gcode:command_error (which resets KTC-Easy to uninitialized).
# This module invokes the configured touch-home command handler directly inside
# try/except so recoverable probe failures can run retry_gcode (nozzle re-clean)
# and retry without uninitializing the toolchanger.

import logging


class TouchHomeRetry:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.command = config.get('command', 'CARTOGRAPHER_TOUCH_HOME').strip().upper()
        if not self.command:
            raise config.error("touch_home_retry: command must not be empty")
        self.max_retries = config.getint('max_retries', 2, minval=0, maxval=5)
        gcode_macro = self.printer.load_object(config, 'gcode_macro')
        self.retry_gcode = gcode_macro.load_template(config, 'retry_gcode', '')
        self.last_attempts = 0
        self.last_retries = 0
        self.last_error = ""
        self.gcode.register_command(
            'CARTOGRAPHER_TOUCH_HOME_RETRY',
            self.cmd_CARTOGRAPHER_TOUCH_HOME_RETRY,
            desc=self.cmd_CARTOGRAPHER_TOUCH_HOME_RETRY_help,
        )

    cmd_CARTOGRAPHER_TOUCH_HOME_RETRY_help = (
        "Run touch homing with nozzle re-clean retries on CommandError"
    )

    def cmd_CARTOGRAPHER_TOUCH_HOME_RETRY(self, gcmd):
        handler = self.gcode.gcode_handlers.get(self.command)
        if handler is None:
            raise gcmd.error(
                "touch_home_retry: command '%s' is not registered" % (self.command,)
            )
        max_retries = gcmd.get_int(
            'RETRIES', self.max_retries, minval=0, maxval=5
        )
        caller_params = dict(gcmd.get_command_parameters())
        self.last_attempts = 0
        self.last_retries = 0
        self.last_error = ""

        for attempt in range(max_retries + 1):
            self.last_attempts = attempt + 1
            try:
                sub_gcmd = self.gcode.create_gcode_command(
                    self.command, self.command, {}
                )
                handler(sub_gcmd)
                self.last_error = ""
                if attempt > 0:
                    gcmd.respond_info(
                        "[TOUCH_HOME_RETRY] %s succeeded on retry %d/%d."
                        % (self.command, attempt, max_retries)
                    )
                return
            except self.gcode.error as err:
                self.last_error = str(err)
                if self.printer.is_shutdown() or attempt >= max_retries:
                    logging.warning(
                        "touch_home_retry: %s failed after %d attempt(s): %s",
                        self.command,
                        attempt + 1,
                        err,
                    )
                    raise
                self.last_retries = attempt + 1
                logging.warning(
                    "touch_home_retry: %s failed (attempt %d/%d): %s; running retry_gcode",
                    self.command,
                    attempt + 1,
                    max_retries + 1,
                    err,
                )
                gcmd.respond_info(
                    "[TOUCH_HOME_RETRY] %s failed (attempt %d/%d): %s. "
                    "Re-cleaning nozzle before retry."
                    % (self.command, attempt + 1, max_retries + 1, err)
                )
                ctx = self.retry_gcode.create_template_context()
                ctx['params'] = caller_params
                ctx['attempt'] = attempt + 1
                ctx['max_retries'] = max_retries
                ctx['error'] = str(err)
                self.retry_gcode.run_gcode_from_command(ctx)

    def get_status(self, eventtime):
        return {
            'command': self.command,
            'max_retries': self.max_retries,
            'last_attempts': self.last_attempts,
            'last_retries': self.last_retries,
            'last_error': self.last_error,
        }


def load_config(config):
    return TouchHomeRetry(config)
